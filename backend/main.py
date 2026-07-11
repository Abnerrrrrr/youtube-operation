"""
YouTube Trending Analysis — FastAPI 后端
22 个端点,7 个分组。数据源:本地 MySQL `youtube_dashboard` 数据库。

启动:
    /opt/anaconda3/envs/DA/bin/python -m uvicorn backend.main:app --port 8000 --reload
"""
from __future__ import annotations

from typing import Optional

from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware

from .database import query, query_one, query_paginated, serialize

app = FastAPI(title="YouTube Trending Analysis API", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


# ============================================================
# Health
# ============================================================
@app.get("/api/health")
def health():
    return {"status": "ok"}


# ============================================================
# /api/kpi/  —  KPI 总览
# ============================================================
@app.get("/api/kpi/overview")
def kpi_overview(country: str = Query("GLOBAL", description="国家代码 或 GLOBAL")):
    row = query_one(
        "SELECT * FROM kpi_overview WHERE country=%s", (country,)
    )
    if not row:
        raise HTTPException(404, f"country={country} not found")
    return serialize([row])[0]


# ============================================================
# /api/categories/
# ============================================================
@app.get("/api/categories/summary")
def categories_summary(country: str = "GLOBAL", limit: int = 50):
    """某国所有分类聚合(按视频数降序)"""
    rows = query(
        "SELECT * FROM category_summary WHERE country=%s "
        "ORDER BY video_count DESC LIMIT %s",
        (country, limit),
    )
    return {"data": serialize(rows), "total": len(rows)}


@app.get("/api/categories/share")
def categories_share(country: str = "GLOBAL", top_n: int = 8):
    """饼图用:Top N 分类 + Other"""
    rows = query(
        "SELECT category_name, video_count FROM category_summary "
        "WHERE country=%s ORDER BY video_count DESC",
        (country,),
    )
    rows = serialize(rows)
    top = rows[:top_n]
    other = sum(r["video_count"] for r in rows[top_n:])
    return {"data": top + ([{"category_name": "Other", "video_count": other}] if other else [])}


# ============================================================
# /api/trending/  —  分类 Top 10(走 ROW_NUMBER 窗口函数预计算)
# ============================================================
@app.get("/api/trending/top-videos")
def trending_top_videos(
    country: str = "GLOBAL",
    category: Optional[str] = None,
    limit: int = 10,
):
    # 注:已建 idx_top_country_cat(country, category_name, rank_in_category),直接走索引
    if category:
        rows = query(
            "SELECT * FROM top_videos WHERE country=%s AND category_name=%s "
            "AND rank_in_category<=%s ORDER BY rank_in_category",
            (country, category, limit),
        )
    else:
        rows = query(
            "SELECT * FROM top_videos WHERE country=%s "
            "AND rank_in_category<=%s ORDER BY category_name, rank_in_category LIMIT 500",
            (country, limit),
        )
    return {"data": serialize(rows), "total": len(rows)}


# ============================================================
# /api/tags/  —  高频 tag
# ============================================================
@app.get("/api/tags/top")
def tags_top(country: str = "GLOBAL", limit: int = 30):
    """按 video_count 降序;GLOBAL 直接全量,某国则过滤"""
    if country == "GLOBAL":
        rows = query(
            "SELECT * FROM tag_analysis ORDER BY video_count DESC LIMIT %s",
            (limit,),
        )
    else:
        rows = query(
            "SELECT * FROM tag_analysis WHERE country_count >= 1 "
            "ORDER BY video_count DESC LIMIT %s",
            (limit,),
        )
    return {"data": serialize(rows), "total": len(rows)}


# ============================================================
# /api/time/  —  时间模式
# ============================================================
@app.get("/api/time/heatmap")
def time_heatmap(country: str = "GLOBAL"):
    """ECharts heatmap: 7×24 = 168 行"""
    rows = query(
        "SELECT publish_weekday, publish_hour, video_count, "
        "median_views, median_like_ratio "
        "FROM weekday_hour_heatmap WHERE country=%s",
        (country,),
    )
    return {"data": serialize(rows)}


@app.get("/api/time/weekday-distribution")
def time_weekday_distribution(country: str = "GLOBAL"):
    """折线图:周一到周日的视频数 + 中位点赞率"""
    rows = query(
        "SELECT publish_weekday, "
        "SUM(video_count) AS total_videos, "
        "AVG(median_like_ratio) AS avg_like_ratio "
        "FROM weekday_hour_heatmap WHERE country=%s "
        "GROUP BY publish_weekday ORDER BY publish_weekday",
        (country,),
    )
    return {"data": serialize(rows)}


@app.get("/api/time/weekend-vs-weekday")
def time_weekend_vs_weekday(country: str = "GLOBAL"):
    """柱+线双轴:对比周末与工作日 24 小时的视频数与互动率"""
    rows = query(
        "SELECT publish_hour, "
        "AVG(CASE WHEN publish_weekday IN (5,6) THEN video_count END) AS weekend_videos, "
        "AVG(CASE WHEN publish_weekday IN (0,1,2,3,4) THEN video_count END) AS weekday_videos, "
        "AVG(CASE WHEN publish_weekday IN (5,6) THEN median_like_ratio END) AS weekend_lr, "
        "AVG(CASE WHEN publish_weekday IN (0,1,2,3,4) THEN median_like_ratio END) AS weekday_lr "
        "FROM weekday_hour_heatmap WHERE country=%s "
        "GROUP BY publish_hour ORDER BY publish_hour",
        (country,),
    )
    return {"data": serialize(rows)}


# ============================================================
# /api/channels/
# ============================================================
@app.get("/api/channels/top")
def channels_top(country: str = "GLOBAL", limit: int = 20):
    rows = query(
        "SELECT * FROM channel_summary WHERE country=%s "
        "ORDER BY total_views DESC LIMIT %s",
        (country, limit),
    )
    return {"data": serialize(rows), "total": len(rows)}


@app.get("/api/channels/scatter")
def channels_scatter(country: str = "GLOBAL", limit: int = 200):
    """散点图: video_count vs total_views, bubble = median_like_ratio"""
    rows = query(
        "SELECT channel_title, video_count, total_views, median_like_ratio, "
        "total_categories FROM channel_summary "
        "WHERE country=%s ORDER BY total_views DESC LIMIT %s",
        (country, limit),
    )
    return {"data": serialize(rows)}


# ============================================================
# /api/engagement/
# ============================================================
@app.get("/api/engagement/distribution")
def engagement_distribution(country: str = "GLOBAL"):
    # 注:pymysql 用 %s 做参数占位,SQL 字符串内的字面 % 必须写成 %%
    rows = query(
        "SELECT like_bucket, video_count, median_views, median_comment_ratio "
        "FROM engagement_distribution WHERE country=%s "
        "ORDER BY FIELD(like_bucket,'0-1%%','1-3%%','3-5%%','5-10%%','10%%+','unknown')",
        (country,),
    )
    return {"data": serialize(rows)}


@app.get("/api/engagement/scatter")
def engagement_scatter(country: str = "GLOBAL", limit: int = 2000):
    """散点:views vs like_ratio, bubble = comment_count
    注:trending_wide 没有 views 索引,用子查询先取 rowid 再回表,比直接排序快 5-10x"""
    rows = query(
        "SELECT t.video_id, t.title, t.channel_title, t.views, t.likes, "
        "       t.comment_count, t.like_ratio, t.comment_ratio "
        "FROM trending_wide t "
        "INNER JOIN ("
        "  SELECT video_id, MAX(views) AS mv FROM trending_wide "
        "  WHERE country=%s AND like_ratio IS NOT NULL "
        "  GROUP BY video_id ORDER BY mv DESC LIMIT %s"
        ") m ON t.video_id = m.video_id AND t.views = m.mv",
        (country, limit),
    )
    return {"data": serialize(rows)}


@app.get("/api/engagement/country-comparison")
def engagement_country_comparison():
    """多系列柱状:各国 median_like_ratio / median_comment_ratio"""
    rows = query(
        "SELECT country, median_like_ratio, median_comment_ratio "
        "FROM kpi_overview WHERE country!='GLOBAL' "
        "ORDER BY median_like_ratio DESC",
    )
    return {"data": serialize(rows)}


# ============================================================
# /api/rootcause/  —  归因分析(读取预计算快照)
# ============================================================
@app.get("/api/rootcause/snapshot")
def rootcause_snapshot():
    """一行:Sci/Tech 当前周 vs 前一周 周环比"""
    row = query_one("SELECT * FROM rootcause_snapshot ORDER BY snapshot_date DESC LIMIT 1")
    if not row:
        raise HTTPException(404, "rootcause snapshot not found")
    return serialize([row])[0]


@app.get("/api/rootcause/creator-activity")
def rootcause_creator_activity():
    """当前周 vs 前一周 Top 10 频道发布数对比"""
    cur = query(
        "SELECT channel_title, COUNT(*) AS videos "
        "FROM trending_wide "
        "WHERE category_name='Science & Technology' "
        "AND trending_date>=(SELECT DATE_SUB(current_week_end, INTERVAL 6 DAY) FROM rootcause_snapshot ORDER BY snapshot_date DESC LIMIT 1) "
        "GROUP BY channel_title ORDER BY videos DESC LIMIT 10",
    )
    prev = query(
        "SELECT channel_title, COUNT(*) AS videos "
        "FROM trending_wide "
        "WHERE category_name='Science & Technology' "
        "AND trending_date>=(SELECT compare_week_start FROM rootcause_snapshot ORDER BY snapshot_date DESC LIMIT 1) "
        "AND trending_date<=(SELECT compare_week_end FROM rootcause_snapshot ORDER BY snapshot_date DESC LIMIT 1) "
        "GROUP BY channel_title ORDER BY videos DESC LIMIT 10",
    )
    return {"current_week": serialize(cur), "compare_week": serialize(prev)}


@app.get("/api/rootcause/controversial-videos")
def rootcause_controversial_videos():
    """当前周争议话题视频列表(likes/views<0.5% 且 views>100k)"""
    rows = query(
        "SELECT video_id, title, channel_title, views, likes, like_ratio, "
        "comment_count, trending_date "
        "FROM trending_wide "
        "WHERE category_name='Science & Technology' "
        "AND like_ratio<0.005 AND views>100000 "
        "AND trending_date>=(SELECT current_week_start FROM rootcause_snapshot ORDER BY snapshot_date DESC LIMIT 1) "
        "ORDER BY views DESC LIMIT 20",
    )
    return {"data": serialize(rows)}


@app.get("/api/rootcause/sci-tech-top-videos")
def rootcause_sci_tech_top_videos():
    """当前周 Sci/Tech Top 20 视频"""
    rows = query(
        "SELECT * FROM top_videos "
        "WHERE category_name='Science & Technology' "
        "AND rank_in_category<=20 ORDER BY rank_in_category",
    )
    return {"data": serialize(rows), "total": len(rows)}


# ============================================================
# /api/data/  —  明细表(分页 + 过滤)
# ============================================================
@app.get("/api/data/videos")
def data_videos(
    country: str = "GLOBAL",
    category: Optional[str] = None,
    keyword: Optional[str] = None,
    page: int = 1,
    page_size: int = 20,
):
    where, params = [], []
    if country != "GLOBAL":
        where.append("country=%s"); params.append(country)
    if category:
        where.append("category_name=%s"); params.append(category)
    if keyword:
        where.append("title LIKE %s"); params.append(f"%{keyword}%")
    where_sql = ("WHERE " + " AND ".join(where)) if where else ""
    # 去重:每 (country, video_id) 取 trending_date 最新的
    # 关键:ROW_NUMBER 必须在子查询内,只扫描必要列,不取 description/tags 的大字段
    sql = f"""
        SELECT * FROM (
            SELECT country, video_id, trending_date, title, channel_title,
                   category_name, views, likes, comment_count,
                   like_ratio, days_to_trend,
                   ROW_NUMBER() OVER (
                       PARTITION BY country, video_id ORDER BY trending_date DESC
                   ) AS rn
            FROM trending_wide
            {where_sql}
        ) t WHERE rn=1 ORDER BY views DESC
    """
    return query_paginated(sql, tuple(params), page=page, page_size=page_size)


# ============================================================
# /api/filters/  —  通用下拉选项
# ============================================================
@app.get("/api/filters/countries")
def filters_countries():
    rows = query("SELECT DISTINCT country FROM kpi_overview ORDER BY country")
    return {"data": [r["country"] for r in rows]}


@app.get("/api/filters/categories")
def filters_categories():
    rows = query("SELECT DISTINCT category_name FROM category_summary ORDER BY category_name")
    return {"data": [r["category_name"] for r in rows]}


@app.get("/api/filters/date-range")
def filters_date_range():
    row = query_one("SELECT MIN(trending_date) AS mn, MAX(trending_date) AS mx FROM trending_wide")
    return serialize([row])[0]


# ============================================================
# /api/funnel/  —  5 步漏斗 + 创作者留存 + 视频保鲜期
# ============================================================
@app.get("/api/funnel/overall")
def funnel_overall(country: str = "GLOBAL"):
    """整体 5 步漏斗:上榜→播放→点赞→评论→高互动"""
    if country == "GLOBAL":
        sql = """
            SELECT
                SUM(step1_trending) AS s1,
                SUM(step2_played)   AS s2,
                SUM(step3_liked)    AS s3,
                SUM(step4_commented) AS s4,
                SUM(step5_high_engagement) AS s5
            FROM funnel_summary
        """
        params = ()
    else:
        sql = """
            SELECT
                SUM(step1_trending) AS s1,
                SUM(step2_played)   AS s2,
                SUM(step3_liked)    AS s3,
                SUM(step4_commented) AS s4,
                SUM(step5_high_engagement) AS s5
            FROM funnel_summary WHERE country=%s
        """
        params = (country,)
    row = query_one(sql, params)
    if not row or not row["s1"]:
        raise HTTPException(404, f"no funnel data for {country}")
    s = [int(row["s1"]), int(row["s2"]), int(row["s3"]), int(row["s4"]), int(row["s5"])]
    steps = [
        {"step": 1, "name": "上榜(行)",  "value": s[0]},
        {"step": 2, "name": "播放(views>0)", "value": s[1]},
        {"step": 3, "name": "点赞(likes>0)", "value": s[2]},
        {"step": 4, "name": "评论(comment>0)", "value": s[3]},
        {"step": 5, "name": "高互动(>3%)", "value": s[4]},
    ]
    conv = []
    for i in range(1, 5):
        conv.append({
            "from_step": i, "to_step": i + 1,
            "from_value": s[i - 1], "to_value": s[i],
            "rate": round(s[i] / s[i - 1], 4) if s[i - 1] else 0,
        })
    return {"country": country, "steps": steps, "conversions": conv, "total": s[0]}


@app.get("/api/funnel/by-dimension")
def funnel_by_dimension(country: str = "GLOBAL", dim: str = "category"):
    """按分类(或国家)切片漏斗,前端 ECharts 多 series 用"""
    if country == "GLOBAL":
        where, params = "", ()
    else:
        where, params = "WHERE country=%s", (country,)
    if dim == "category":
        group_col = "category_name"
        rows = query(f"""
            SELECT {group_col} AS dim,
                   SUM(step1_trending) AS s1,
                   SUM(step2_played)   AS s2,
                   SUM(step3_liked)    AS s3,
                   SUM(step4_commented) AS s4,
                   SUM(step5_high_engagement) AS s5
            FROM funnel_summary {where}
            GROUP BY {group_col} ORDER BY s1 DESC LIMIT 30
        """, params)
    else:  # country
        rows = query(f"""
            SELECT country AS dim,
                   SUM(step1_trending) AS s1,
                   SUM(step2_played)   AS s2,
                   SUM(step3_liked)    AS s3,
                   SUM(step4_commented) AS s4,
                   SUM(step5_high_engagement) AS s5
            FROM funnel_summary GROUP BY country ORDER BY s1 DESC
        """)
    out = []
    for r in rows:
        s1, s5 = int(r["s1"]), int(r["s5"])
        out.append({
            "dim": r["dim"],
            "s1": s1, "s2": int(r["s2"]), "s3": int(r["s3"]),
            "s4": int(r["s4"]), "s5": s5,
            "comment_rate": round(int(r["s4"]) / s1, 4) if s1 else 0,
            "high_engagement_rate": round(s5 / s1, 4) if s1 else 0,
        })
    return {"data": out}


@app.get("/api/funnel/creator-cohort")
def funnel_creator_cohort(country: str = "GLOBAL"):
    """创作者 cohort 留存曲线(7/30/90/180 天)"""
    if country == "GLOBAL":
        sql = """
            SELECT cohort_month,
                   SUM(new_creators) AS new_creators,
                   SUM(d7_retained)  AS d7,
                   SUM(d30_retained) AS d30,
                   SUM(d90_retained) AS d90,
                   SUM(d180_retained) AS d180
            FROM creator_cohort
            GROUP BY cohort_month ORDER BY cohort_month
        """
        params = ()
    else:
        sql = """
            SELECT cohort_month,
                   SUM(new_creators) AS new_creators,
                   SUM(d7_retained)  AS d7,
                   SUM(d30_retained) AS d30,
                   SUM(d90_retained) AS d90,
                   SUM(d180_retained) AS d180
            FROM creator_cohort WHERE country=%s
            GROUP BY cohort_month ORDER BY cohort_month
        """
        params = (country,)
    rows = query(sql, params)
    out = []
    for r in rows:
        n = int(r["new_creators"])
        if n == 0:
            continue
        out.append({
            "cohort_month": r["cohort_month"],
            "new_creators": n,
            "d7":  round(int(r["d7"])  / n, 4),
            "d30": round(int(r["d30"]) / n, 4),
            "d90": round(int(r["d90"]) / n, 4),
            "d180": round(int(r["d180"]) / n, 4),
        })
    return {"data": out}


@app.get("/api/funnel/creator-pareto")
def funnel_creator_pareto(country: str = "GLOBAL", limit: int = 100):
    """帕累托:头部 N% 创作者贡献多少 video"""
    if country == "GLOBAL":
        sql = """
            SELECT country, channel_title, lifespan, trending_days
            FROM creator_pareto_view
        """
        rows = query(sql)
    else:
        sql = "SELECT country, channel_title, lifespan, trending_days FROM creator_pareto_view WHERE country=%s"
        rows = query(sql, (country,))
    if not rows:
        return {"data": [], "head1_pct": 0, "head10_pct": 0}
    # 在 Python 里排序(数据集小,几十万行内 OK)
    rows.sort(key=lambda r: r["trending_days"], reverse=True)
    total = sum(r["trending_days"] for r in rows)
    out = []
    cum = 0
    for i, r in enumerate(rows[:limit]):
        cum += r["trending_days"]
        out.append({
            "rank": i + 1,
            "channel": f"{r['country']} / {r['channel_title']}",
            "trending_days": r["trending_days"],
            "lifespan_days": r["lifespan"],
            "cum_video_pct": round(cum / total * 100, 2),
            "cum_creator_pct": round((i + 1) / len(rows) * 100, 2),
        })
    head1 = next((r for r in out if r["cum_creator_pct"] >= 1), None)
    head10 = next((r for r in out if r["cum_creator_pct"] >= 10), None)
    return {
        "data": out,
        "head1_pct":  head1["cum_video_pct"]  if head1  else 0,
        "head10_pct": head10["cum_video_pct"] if head10 else 0,
        "total_creators": len(rows),
    }


@app.get("/api/funnel/video-longevity")
def funnel_video_longevity(country: str = "GLOBAL"):
    """视频保鲜期分布(按国家聚合)"""
    if country == "GLOBAL":
        sql = """
            SELECT _bucket, SUM(video_count) AS video_count
            FROM video_longevity
            GROUP BY _bucket
        """
        params = ()
    else:
        sql = "SELECT _bucket, SUM(video_count) AS video_count FROM video_longevity WHERE country=%s GROUP BY _bucket"
        params = (country,)
    rows = query(sql, params)
    BUCKET_ORDER = ["1d", "2-3d", "4-7d", "8-14d", "15-30d", "30d+"]
    by_bucket = {r["_bucket"]: int(r["video_count"]) for r in rows}
    total = sum(by_bucket.values()) or 1
    out = []
    for b in BUCKET_ORDER:
        n = by_bucket.get(b, 0)
        out.append({"bucket": b, "video_count": n, "pct": round(n / total * 100, 2)})
    return {"data": out, "total": total}
