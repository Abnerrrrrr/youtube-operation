"""
YouTube Trending Video 数据管道:清洗 10 国原始 CSV + 10 JSON
→ 派生互动率指标 → 8 张聚合表 → 写入本地 MySQL

为 FastAPI 后端和前端 Dashboard 提供高效数据源。
运行示例:
    /opt/anaconda3/envs/DA/bin/python data_pipeline.py
"""
from __future__ import annotations

import os
import json
import sqlite3
import warnings
from datetime import datetime, timedelta
from pathlib import Path

import pandas as pd
import numpy as np
import pymysql
from sqlalchemy import create_engine, text

warnings.filterwarnings("ignore")

# ============================================================
# 配置(全部从 .env 读取,缺省值在下方给出)
# ============================================================
ROOT_DIR = Path(__file__).parent
# 极简 .env 解析(避免引入 python-dotenv 依赖)
_env_path = ROOT_DIR / ".env"
if _env_path.exists():
    for _line in _env_path.read_text(encoding="utf-8").splitlines():
        _line = _line.strip()
        if not _line or _line.startswith("#") or "=" not in _line:
            continue
        _k, _v = _line.split("=", 1)
        os.environ.setdefault(_k.strip(), _v.strip())

MYSQL_HOST = os.getenv("MYSQL_HOST", "127.0.0.1")
MYSQL_PORT = int(os.getenv("MYSQL_PORT", "3306"))
MYSQL_USER = os.getenv("MYSQL_USER", "root")
MYSQL_PASSWORD = os.getenv("MYSQL_PASSWORD", "")
MYSQL_DB = os.getenv("MYSQL_DB", "youtube_dashboard")
MYSQL_CHARSET = "utf8mb4"

DATA_DIR = ROOT_DIR / "data"
DATA_DIR = DATA_DIR  # 已通过 ln -s 软链

COUNTRIES = ["US", "GB", "DE", "FR", "CA", "IN", "JP", "KR", "MX", "RU"]

# ============================================================
# 工具函数
# ============================================================
def parse_yyddmm(s: str) -> pd.Timestamp:
    """YouTube 的 trending_date 格式为 YY.DD.MM(非美式!非欧式!),例如 17.14.11 = 2017-11-14"""
    return pd.to_datetime(s, format="%y.%d.%m")


def load_categories(country: str) -> dict:
    """读取 {country}_category_id.json,返回 {category_id(int): name(str)}"""
    path = DATA_DIR / f"{country}_category_id.json"
    with open(path, "r", encoding="utf-8") as f:
        data = json.load(f)
    return {int(item["id"]): item["snippet"]["title"] for item in data["items"]}


def mysql_engine(db: str | None = None):
    """构造 SQLAlchemy engine。db=None 时连 server(用于创建数据库)"""
    target = db if db else ""
    url = (
        f"mysql+pymysql://{MYSQL_USER}:{MYSQL_PASSWORD}"
        f"@{MYSQL_HOST}:{MYSQL_PORT}/{target}?charset={MYSQL_CHARSET}"
    )
    return create_engine(url, pool_pre_ping=True, pool_recycle=3600)


def ensure_database():
    """若 youtube_dashboard 数据库不存在则创建"""
    server_engine = mysql_engine(db=None)
    with server_engine.connect() as conn:
        conn.execute(text(
            f"CREATE DATABASE IF NOT EXISTS `{MYSQL_DB}` "
            f"DEFAULT CHARACTER SET {MYSQL_CHARSET} COLLATE utf8mb4_unicode_ci"
        ))
    server_engine.dispose()
    print(f"✓ 数据库 `{MYSQL_DB}` 已就绪")


def df_to_mysql(df: pd.DataFrame, table: str, engine) -> None:
    """DataFrame → MySQL(若存在则替换),并自动建索引(若表已存在则跳过)"""
    df.to_sql(table, engine, if_exists="replace", index=False, chunksize=10000)
    print(f"  ✓ {table}: {len(df):,} 行 × {len(df.columns)} 列")


# ============================================================
# Step 1: 加载 10 个国家的原始 CSV
# ============================================================
print("=" * 60)
print("Step 1: 加载 10 国原始数据 + 10 份分类 JSON")
print("=" * 60)

category_maps: dict[str, dict[int, str]] = {}
country_dfs: list[pd.DataFrame] = []

for c in COUNTRIES:
    csv_path = DATA_DIR / f"{c}videos.csv"
    df = pd.read_csv(
        csv_path,
        encoding="utf-8",
        encoding_errors="replace",  # JP/CN/KR 含非 UTF-8 字节时降级为 �,不影响数值列
        usecols=[
            "video_id", "trending_date", "title", "channel_title", "category_id",
            "publish_time", "tags", "views", "likes", "dislikes", "comment_count",
            "thumbnail_link", "comments_disabled", "ratings_disabled",
            "video_error_or_removed", "description",
        ],
        dtype={
            "video_id": "string",
            "title": "string",
            "channel_title": "string",
            "tags": "string",
            "thumbnail_link": "string",
            "description": "string",
        },
    )
    raw_n = len(df)

    # ---------- 字段规整 ----------
    # 1) trending_date: YY.DD.MM → datetime
    df["trending_date"] = df["trending_date"].apply(parse_yyddmm)

    # 2) publish_time: ISO 8601 → datetime
    df["publish_time"] = pd.to_datetime(df["publish_time"], utc=True, errors="coerce")
    df["publish_date"] = df["publish_time"].dt.tz_convert(None).dt.normalize()

    # 3) 国家标签
    df["country"] = c

    # 4) 过滤已下架/错误视频(US 约 1.7%,其他 < 1%)
    df = df[~df["video_error_or_removed"].astype(bool)].copy()

    # 5) 关闭评论/评分 → 数值字段置 NaN
    df.loc[df["comments_disabled"].astype(bool), "comment_count"] = np.nan
    df.loc[df["ratings_disabled"].astype(bool), ["likes", "dislikes"]] = np.nan, np.nan

    # 6) JP 不使用 category_id 29(其他国家也极少出现)
    if c == "JP":
        df = df[df["category_id"] != 29]

    # 7) 分类名映射
    cat_map = load_categories(c)
    category_maps[c] = cat_map
    df["category_name"] = df["category_id"].map(cat_map).fillna("Unknown")

    # 8) 派生时间维度
    df["publish_hour"] = df["publish_time"].dt.hour
    df["publish_weekday"] = df["publish_time"].dt.dayofweek  # 0=Mon ... 6=Sun

    # 9) tags 清洗:切 |, 统计数量
    def safe_tag_count(s):
        if not isinstance(s, str) or not s.strip():
            return 0
        return len([t for t in s.split("|") if t.strip() and t.strip().lower() != "[none]"])
    df["tag_count"] = df["tags"].apply(safe_tag_count)

    # 10) title 派生
    df["title_length"] = df["title"].fillna("").str.len()
    df["title_has_upper"] = df["title"].fillna("").str.contains(r"[A-Z]").astype(int)

    # 11) 互动率(NaN 安全)
    df["like_ratio"] = df["likes"] / df["views"].replace(0, np.nan)
    df["comment_ratio"] = df["comment_count"] / df["views"].replace(0, np.nan)
    df["dislike_ratio"] = df["dislikes"] / (df["likes"].fillna(0) + df["dislikes"].fillna(0)).replace(0, np.nan)

    # 12) 首发到上榜天数
    df["days_to_trend"] = (df["trending_date"] - df["publish_date"]).dt.days

    print(f"  {c}: 原始 {raw_n:>6,} → 清洗后 {len(df):>6,} 行 "
          f"({len(df['video_id'].unique()):,} unique videos)")
    country_dfs.append(df)

# ============================================================
# Step 2: 合并为单一宽表 trending_wide
# ============================================================
print("\n" + "=" * 60)
print("Step 2: 合并为单一宽表 trending_wide")
print("=" * 60)

WIDE_COLS = [
    "video_id", "trending_date", "country", "title", "channel_title",
    "category_id", "category_name", "publish_time", "publish_date",
    "publish_hour", "publish_weekday", "tags", "tag_count",
    "title_length", "title_has_upper", "views", "likes", "dislikes",
    "comment_count", "comments_disabled", "ratings_disabled",
    "days_to_trend", "like_ratio", "comment_ratio", "dislike_ratio",
]

trending_wide = pd.concat(country_dfs, ignore_index=True)[WIDE_COLS]
trending_wide["trending_date"] = pd.to_datetime(trending_wide["trending_date"])
trending_wide["publish_date"] = pd.to_datetime(trending_wide["publish_date"])
trending_wide["publish_time"] = pd.to_datetime(trending_wide["publish_time"], utc=True)

print(f"  宽表: {len(trending_wide):,} 行 × {len(trending_wide.columns)} 列")
print(f"  时间跨度: {trending_wide['trending_date'].min().date()} ~ "
      f"{trending_wide['trending_date'].max().date()}")
print(f"  覆盖国家: {sorted(trending_wide['country'].unique())}")
print(f"  分类数: {trending_wide['category_name'].nunique()}")

# ============================================================
# Step 3: 8 张聚合表
# ============================================================
print("\n" + "=" * 60)
print("Step 3: 生成 8 张聚合表")
print("=" * 60)

# 3.1 kpi_overview — 每国 + 一行 GLOBAL
rows = []
for c, sub in trending_wide.groupby("country"):
    rows.append({
        "country": c,
        "total_videos": int(sub["video_id"].nunique()),
        "total_trending_rows": int(len(sub)),
        "total_channels": int(sub["channel_title"].nunique()),
        "total_views": int(sub["views"].sum()),
        "total_likes": int(sub["likes"].sum(skipna=True)),
        "total_comments": int(sub["comment_count"].sum(skipna=True)),
        "median_like_ratio": float(sub["like_ratio"].median(skipna=True)),
        "median_comment_ratio": float(sub["comment_ratio"].median(skipna=True)),
        "median_days_to_trend": float(sub["days_to_trend"].median(skipna=True)),
    })
# GLOBAL 行
g = trending_wide
rows.append({
    "country": "GLOBAL",
    "total_videos": int(g["video_id"].nunique()),
    "total_trending_rows": int(len(g)),
    "total_channels": int(g["channel_title"].nunique()),
    "total_views": int(g["views"].sum()),
    "total_likes": int(g["likes"].sum(skipna=True)),
    "total_comments": int(g["comment_count"].sum(skipna=True)),
    "median_like_ratio": float(g["like_ratio"].median(skipna=True)),
    "median_comment_ratio": float(g["comment_ratio"].median(skipna=True)),
    "median_days_to_trend": float(g["days_to_trend"].median(skipna=True)),
})
kpi_overview = pd.DataFrame(rows)
print(f"  ✓ kpi_overview: {len(kpi_overview)} 行 (10 国 + GLOBAL)")

# 3.2 category_summary
category_summary = (
    trending_wide.groupby(["country", "category_name"])
    .agg(
        video_count=("video_id", "nunique"),
        trending_rows=("video_id", "count"),
        total_views=("views", "sum"),
        median_views=("views", "median"),
        median_like_ratio=("like_ratio", "median"),
        median_comment_ratio=("comment_ratio", "median"),
        top_channel=("channel_title", lambda s: s.value_counts().idxmax()),
    )
    .reset_index()
)
print(f"  ✓ category_summary: {len(category_summary)} 行")

# 3.3 daily_trending
daily_trending = (
    trending_wide.groupby(["country", "trending_date"])
    .agg(
        video_count=("video_id", "nunique"),
        distinct_channels=("channel_title", "nunique"),
        total_views=("views", "sum"),
        median_likes=("likes", "median"),
        median_like_ratio=("like_ratio", "median"),
    )
    .reset_index()
)
print(f"  ✓ daily_trending: {len(daily_trending)} 行")

# 3.4 top_videos — 用 SQL ROW_NUMBER 窗口函数实现(Project.md 2 节硬要求)
#    规则:每(country, category)按 views 降序取该 video 在该 category 的最高 views 行
video_peak = (
    trending_wide.sort_values("views", ascending=False)
    .drop_duplicates(subset=["country", "category_name", "video_id"], keep="first")
)
print(f"  ✓ 视频去重峰值: {len(video_peak):,} 行")

# 3.5 channel_summary
channel_summary = (
    trending_wide.groupby(["country", "channel_title"])
    .agg(
        video_count=("video_id", "nunique"),
        total_views=("views", "sum"),
        median_views=("views", "median"),
        median_like_ratio=("like_ratio", "median"),
        total_categories=("category_name", "nunique"),
        first_trending_date=("trending_date", "min"),
        last_trending_date=("trending_date", "max"),
    )
    .reset_index()
)
print(f"  ✓ channel_summary: {len(channel_summary)} 行")

# 3.6 tag_analysis
def safe_tag_split(s):
    if not isinstance(s, str) or not s.strip():
        return []
    return [t.strip().lower() for t in s.split("|") if t.strip() and t.strip().lower() != "[none]"]

tag_long = (
    trending_wide[["video_id", "country", "views", "like_ratio", "comment_ratio", "tags"]]
    .assign(tag_list=lambda d: d["tags"].apply(safe_tag_split))
    .explode("tag_list")
    .rename(columns={"tag_list": "tag"})
)
tag_long = tag_long[tag_long["tag"].notna() & (tag_long["tag"] != "")]
tag_analysis = (
    tag_long.groupby("tag")
    .agg(
        video_count=("video_id", "nunique"),
        country_count=("country", "nunique"),
        avg_views=("views", "mean"),
        median_like_ratio=("like_ratio", "median"),
        median_comment_ratio=("comment_ratio", "median"),
    )
    .reset_index()
    .sort_values("video_count", ascending=False)
)
print(f"  ✓ tag_analysis: {len(tag_analysis):,} 行 (unique tags)")

# 3.7 weekday_hour_heatmap
weekday_hour_heatmap = (
    trending_wide.groupby(["country", "publish_weekday", "publish_hour"])
    .agg(
        video_count=("video_id", "count"),
        median_views=("views", "median"),
        median_like_ratio=("like_ratio", "median"),
    )
    .reset_index()
)
print(f"  ✓ weekday_hour_heatmap: {len(weekday_hour_heatmap)} 行")

# 3.8 engagement_distribution — like_ratio 桶
def like_bucket(x):
    if pd.isna(x):
        return "unknown"
    if x < 0.01:
        return "0-1%"
    if x < 0.03:
        return "1-3%"
    if x < 0.05:
        return "3-5%"
    if x < 0.10:
        return "5-10%"
    return "10%+"
trending_wide["_like_bucket"] = trending_wide["like_ratio"].apply(like_bucket)
engagement_distribution = (
    trending_wide.groupby(["country", "_like_bucket"])
    .agg(
        video_count=("video_id", "count"),
        median_views=("views", "median"),
        median_comment_ratio=("comment_ratio", "median"),
    )
    .reset_index()
    .rename(columns={"_like_bucket": "like_bucket"})
)
# 固定桶顺序
BUCKET_ORDER = ["0-1%", "1-3%", "3-5%", "5-10%", "10%+", "unknown"]
engagement_distribution["_ord"] = engagement_distribution["like_bucket"].map(
    {b: i for i, b in enumerate(BUCKET_ORDER)}
)
engagement_distribution = (
    engagement_distribution.sort_values(["country", "_ord"])
    .drop(columns="_ord")
    .reset_index(drop=True)
)
print(f"  ✓ engagement_distribution: {len(engagement_distribution)} 行")

# 3.8 funnel_summary — 5 步漏斗(按 country × category)
#  Step1 上榜 → Step2 播放(几乎100%) → Step3 点赞 → Step4 评论 → Step5 高互动(like_ratio>3%)
print("\n  计算 5 步漏斗(funnel_summary)...")
tw = trending_wide.copy()
tw["_step3"] = (tw["likes"] > 0).astype(int)
tw["_step4"] = (tw["comment_count"].notna() & (tw["comment_count"] > 0)).astype(int)
tw["_step5"] = (tw["like_ratio"] > 0.03).astype(int)
funnel_summary = (
    tw.groupby(["country", "category_name"])
    .agg(
        step1_trending=("video_id", "count"),
        step2_played=("views", lambda s: (s > 0).sum()),
        step3_liked=("_step3", "sum"),
        step4_commented=("_step4", "sum"),
        step5_high_engagement=("_step5", "sum"),
    )
    .reset_index()
)
# 步进转化率
STEP_COL = {1: 'step1_trending', 2: 'step2_played', 3: 'step3_liked',
            4: 'step4_commented', 5: 'step5_high_engagement'}
for s1, s2 in [(1, 2), (2, 3), (3, 4), (4, 5)]:
    funnel_summary[f"conv_{s1}to{s2}"] = (
        funnel_summary[STEP_COL[s2]]
        / funnel_summary[STEP_COL[s1]].replace(0, np.nan)
    ).round(4)
print(f"  ✓ funnel_summary: {len(funnel_summary)} 行")

# 3.9 creator_cohort — 创作者留存(7/30/90/180 天)
print("\n  计算创作者 cohort 留存(creator_cohort)...")
ch_meta = (
    trending_wide.groupby(["country", "channel_title"])
    .agg(
        first=("trending_date", "min"),
        last=("trending_date", "max"),
    )
    .reset_index()
)
ch_meta["lifespan"] = (ch_meta["last"] - ch_meta["first"]).dt.days
ch_meta["cohort_month"] = ch_meta["first"].dt.to_period("M").astype(str)
creator_cohort = ch_meta.groupby(["country", "cohort_month"]).agg(
    new_creators=("channel_title", "count"),
    d7_retained=("lifespan", lambda s: (s >= 7).sum()),
    d30_retained=("lifespan", lambda s: (s >= 30).sum()),
    d90_retained=("lifespan", lambda s: (s >= 90).sum()),
    d180_retained=("lifespan", lambda s: (s >= 180).sum()),
).reset_index()
for d in [7, 30, 90, 180]:
    creator_cohort[f"retention_{d}d"] = (
        creator_cohort[f"d{d}_retained"] / creator_cohort["new_creators"].replace(0, np.nan)
    ).round(4)
print(f"  ✓ creator_cohort: {len(creator_cohort)} 行  (按国家×月份)")

# 3.10 video_longevity — 视频保鲜期分布
print("\n  计算视频保鲜期(video_longevity)...")
vid_days = (
    trending_wide.groupby(["country", "video_id"])
    .agg(days=("trending_date", "nunique"))
    .reset_index()
)
vid_with_cat = vid_days.merge(
    trending_wide[["country", "video_id", "category_name"]].drop_duplicates(["country", "video_id"]),
    on=["country", "video_id"], how="left",
)
def longevity_bucket(d):
    if d == 1: return "1d"
    if d <= 3: return "2-3d"
    if d <= 7: return "4-7d"
    if d <= 14: return "8-14d"
    if d <= 30: return "15-30d"
    return "30d+"
vid_with_cat["_bucket"] = vid_with_cat["days"].apply(longevity_bucket)
LONGEVITY_ORDER = ["1d", "2-3d", "4-7d", "8-14d", "15-30d", "30d+"]
video_longevity = (
    vid_with_cat.groupby(["country", "category_name", "_bucket"])
    .size().reset_index(name="video_count")
)
video_longevity["_ord"] = video_longevity["_bucket"].map({b: i for i, b in enumerate(LONGEVITY_ORDER)})
video_longevity = (
    video_longevity.sort_values(["country", "category_name", "_ord"])
    .drop(columns="_ord").reset_index(drop=True)
)
print(f"  ✓ video_longevity: {len(video_longevity)} 行")

# 3.9 rootcause_snapshot — 最后一周 vs 前一周 Sci/Tech 周环比
print("\n" + "=" * 60)
print("Step 3-bonus: 计算 RootCause 周环比快照(Sci/Tech)")
print("=" * 60)
max_date = trending_wide["trending_date"].max()
cur_start = max_date - pd.Timedelta(days=6)
prev_start = max_date - pd.Timedelta(days=13)
prev_end = max_date - pd.Timedelta(days=7)
print(f"  当前周: {cur_start.date()} ~ {max_date.date()}")
print(f"  对比周: {prev_start.date()} ~ {prev_end.date()}")

cur = trending_wide[
    (trending_wide["trending_date"] >= cur_start) &
    (trending_wide["category_name"] == "Science & Technology")
]
prev = trending_wide[
    (trending_wide["trending_date"] >= prev_start) &
    (trending_wide["trending_date"] <= prev_end) &
    (trending_wide["category_name"] == "Science & Technology")
]

cur_lr = cur["like_ratio"].median()
prev_lr = prev["like_ratio"].median()
delta_pct = (cur_lr - prev_lr) / prev_lr * 100 if prev_lr else 0.0

# 5 项归因检查
# (1) 节假日
holidays_in_cur = [d for d in cur["trending_date"].dt.date.unique() if d.month == 5 and 25 <= d.day <= 31]
ext_env_flag = "WARN" if holidays_in_cur else "OK"

# (2) 创作者活跃度
cur_top_channels = cur["channel_title"].value_counts().head(10)
prev_top_channels = prev["channel_title"].value_counts().head(10)
common = set(cur_top_channels.index) & set(prev_top_channels.index)
cur_active = cur_top_channels[cur_top_channels.index.isin(common)].sum()
prev_active = prev_top_channels[prev_top_channels.index.isin(common)].sum()
creator_drop_pct = (1 - cur_active / prev_active) * 100 if prev_active else 0
creator_flag = "WARN" if creator_drop_pct > 20 else "OK"

# (3) 争议话题:likes/views < 0.5% 且 views > 100k
cur_controv = ((cur["like_ratio"] < 0.005) & (cur["views"] > 100_000)).sum()
prev_controv = ((prev["like_ratio"] < 0.005) & (prev["views"] > 100_000)).sum()
controversial_flag = "WARN" if cur_controv > prev_controv else "OK"

# (4) 新视频占比(首发到上榜 < 3 天的算"新")
cur_new = (cur["days_to_trend"] < 3).mean()
prev_new = (prev["days_to_trend"] < 3).mean()
new_video_flag = "WARN" if cur_new < prev_new * 0.8 else "OK"

# (5) Sci/Tech 占比稳定性
cur_share = len(cur) / len(trending_wide[trending_wide["trending_date"] >= cur_start])
prev_share = len(prev) / len(trending_wide[
    (trending_wide["trending_date"] >= prev_start) &
    (trending_wide["trending_date"] <= prev_end)
])
share_change_pp = (cur_share - prev_share) * 100
share_flag = "WARN" if abs(share_change_pp) > 3 else "OK"

rootcause_snapshot = pd.DataFrame([{
    "snapshot_date": max_date.date().isoformat(),
    "current_week_start": cur_start.date().isoformat(),
    "current_week_end": max_date.date().isoformat(),
    "compare_week_start": prev_start.date().isoformat(),
    "compare_week_end": prev_end.date().isoformat(),
    "category": "Science & Technology",
    "current_like_ratio": float(cur_lr),
    "prev_like_ratio": float(prev_lr),
    "delta_pct": float(delta_pct),
    "current_video_count": int(len(cur)),
    "prev_video_count": int(len(prev)),
    "check_external_env": ext_env_flag,
    "check_creator_activity": creator_flag,
    "creator_drop_pct": float(creator_drop_pct),
    "check_controversial": controversial_flag,
    "current_controversial_count": int(cur_controv),
    "prev_controversial_count": int(prev_controv),
    "check_new_video_ratio": new_video_flag,
    "current_new_video_pct": float(cur_new * 100),
    "prev_new_video_pct": float(prev_new * 100),
    "check_category_share": share_flag,
    "current_share_pct": float(cur_share * 100),
    "prev_share_pct": float(prev_share * 100),
}])
print(f"  ✓ 当前周 like_ratio: {cur_lr:.4f}")
print(f"  ✓ 对比周 like_ratio: {prev_lr:.4f}")
print(f"  ✓ Δ%: {delta_pct:+.2f}%")
print(f"  ✓ 5 项检查: ext={ext_env_flag} | creator={creator_flag}({creator_drop_pct:+.1f}%) "
      f"| controversial={controversial_flag} | new_video={new_video_flag} | share={share_flag}")

# ============================================================
# Step 4: 写入 MySQL
# ============================================================
print("\n" + "=" * 60)
print("Step 4: 写入 MySQL")
print("=" * 60)

ensure_database()
engine = mysql_engine(db=MYSQL_DB)

# 主宽表(完整 25 列)
df_to_mysql(trending_wide, "trending_wide", engine)

# 8 张聚合表 + 1 张快照 + 3 张漏斗表
for name, table in [
    ("kpi_overview", kpi_overview),
    ("category_summary", category_summary),
    ("daily_trending", daily_trending),
    ("channel_summary", channel_summary),
    ("tag_analysis", tag_analysis),
    ("weekday_hour_heatmap", weekday_hour_heatmap),
    ("engagement_distribution", engagement_distribution),
    ("rootcause_snapshot", rootcause_snapshot),
    ("funnel_summary", funnel_summary),
    ("creator_cohort", creator_cohort),
    ("video_longevity", video_longevity),
]:
    df_to_mysql(table, name, engine)

# top_videos 走 SQL 窗口函数(写入前 drop_duplicates 已做过,这里再创建 rank)
# 选 trending_wide 中每 (country, category, video) 的最高 views 行
top_videos_pre = (
    trending_wide.sort_values("views", ascending=False)
    .drop_duplicates(subset=["country", "category_name", "video_id"], keep="first")[
        ["country", "category_name", "video_id", "title", "channel_title",
         "views", "likes", "comment_count", "like_ratio", "comment_ratio",
         "trending_date", "days_to_trend"]
    ]
)
df_to_mysql(top_videos_pre, "top_videos_pre", engine)
print("  → 用 SQL ROW_NUMBER 给 top_videos_pre 打 rank ...")

with engine.connect() as conn:
    conn.execute(text("DROP TABLE IF EXISTS top_videos"))
    # 显式 DDL:把 country/category_name 设为 VARCHAR 长度,避免被推断成 TEXT 导致索引报错
    conn.execute(text("""
        CREATE TABLE top_videos AS
        SELECT
            country, category_name, video_id, title, channel_title,
            views, likes, comment_count, like_ratio, comment_ratio,
            trending_date, days_to_trend,
            ROW_NUMBER() OVER (
                PARTITION BY country, category_name
                ORDER BY views DESC
            ) AS rank_in_category
        FROM top_videos_pre
    """))
    # 把字符串列强制改为 VARCHAR 长度(MySQL 5.7 在 CREATE TABLE AS SELECT 不会继承精确类型)
    conn.execute(text("ALTER TABLE top_videos MODIFY country VARCHAR(4) NOT NULL"))
    conn.execute(text("ALTER TABLE top_videos MODIFY category_name VARCHAR(60) NOT NULL"))
    conn.execute(text("ALTER TABLE top_videos MODIFY video_id VARCHAR(20) NOT NULL"))
    conn.execute(text("ALTER TABLE top_videos MODIFY title VARCHAR(255)"))
    conn.execute(text("ALTER TABLE top_videos MODIFY channel_title VARCHAR(120)"))
    # 关键索引(为前端查询性能)
    conn.execute(text("CREATE INDEX idx_top_country_cat ON top_videos(country, category_name, rank_in_category)"))
    conn.execute(text("CREATE INDEX idx_heatmap_country ON weekday_hour_heatmap(country(4), publish_weekday, publish_hour)"))
    conn.execute(text("CREATE INDEX idx_daily_country_date ON daily_trending(country(4), trending_date)"))
    conn.execute(text("CREATE INDEX idx_category_country ON category_summary(country(4), category_name(60))"))
    conn.execute(text("CREATE INDEX idx_channel_country ON channel_summary(country(4), total_views)"))
    conn.execute(text("CREATE INDEX idx_engagement_country ON engagement_distribution(country(4), like_bucket(10))"))
    conn.execute(text("CREATE INDEX idx_funnel_country_cat ON funnel_summary(country(4), category_name(60))"))
    conn.execute(text("CREATE INDEX idx_creator_cohort ON creator_cohort(country(4), cohort_month(7))"))
    conn.execute(text("CREATE INDEX idx_video_longevity ON video_longevity(country(4), category_name(60), _bucket(10))"))
    conn.commit()

    # 统计
    n_top = conn.execute(text("SELECT COUNT(*) FROM top_videos")).fetchone()[0]
    print(f"  ✓ top_videos: {n_top:,} 行 (含 rank_in_category 1..N)")

    # 其他表的字符串列也收紧,避免日后建索引触发 1170
    for ddl in [
        "ALTER TABLE kpi_overview MODIFY country VARCHAR(8) NOT NULL",
        "ALTER TABLE category_summary MODIFY country VARCHAR(4) NOT NULL",
        "ALTER TABLE category_summary MODIFY category_name VARCHAR(60) NOT NULL",
        "ALTER TABLE daily_trending MODIFY country VARCHAR(4) NOT NULL",
        "ALTER TABLE channel_summary MODIFY country VARCHAR(4) NOT NULL",
        "ALTER TABLE channel_summary MODIFY channel_title VARCHAR(120) NOT NULL",
        "ALTER TABLE engagement_distribution MODIFY country VARCHAR(4) NOT NULL",
        "ALTER TABLE engagement_distribution MODIFY like_bucket VARCHAR(12) NOT NULL",
        "ALTER TABLE rootcause_snapshot MODIFY category VARCHAR(60) NOT NULL",
        "ALTER TABLE funnel_summary MODIFY country VARCHAR(4) NOT NULL",
        "ALTER TABLE funnel_summary MODIFY category_name VARCHAR(60) NOT NULL",
        "ALTER TABLE creator_cohort MODIFY country VARCHAR(4) NOT NULL",
        "ALTER TABLE creator_cohort MODIFY cohort_month VARCHAR(7) NOT NULL",
        "ALTER TABLE video_longevity MODIFY country VARCHAR(4) NOT NULL",
        "ALTER TABLE video_longevity MODIFY category_name VARCHAR(60) NOT NULL",
        "ALTER TABLE video_longevity MODIFY _bucket VARCHAR(10) NOT NULL",
    ]:
        conn.execute(text(ddl))

    # 给 trending_wide 加索引(前端 3 个慢查询依赖)
    #   - (country, category_name) → /api/data/videos, /api/engagement/scatter
    #   - (country, views)         → /api/engagement/scatter 排序
    #   - (country, video_id, trending_date) → /api/data/videos ROW_NUMBER 优化
    for ddl in [
        "CREATE INDEX idx_tw_country_cat ON trending_wide(country, category_name(60))",
        "CREATE INDEX idx_tw_country_views ON trending_wide(country, views)",
        "CREATE INDEX idx_tw_country_vid_date ON trending_wide(country, video_id, trending_date)",
    ]:
        try:
            conn.execute(text(ddl))
            print(f"  ✓ 已建索引: {ddl[:80]}")
        except Exception as e:
            # 已存在则跳过
            print(f"  (跳过) {ddl[:80]}: {type(e).__name__}")
    conn.commit()

engine.dispose()

# ============================================================
# Step 5: 验收
# ============================================================
print("\n" + "=" * 60)
print("Step 5: 验收")
print("=" * 60)

engine = mysql_engine(db=MYSQL_DB)
with engine.connect() as conn:
    tables = ["trending_wide", "kpi_overview", "category_summary", "daily_trending",
              "top_videos", "channel_summary", "tag_analysis", "weekday_hour_heatmap",
              "engagement_distribution", "rootcause_snapshot"]
    for t in tables:
        n = conn.execute(text(f"SELECT COUNT(*) FROM {t}")).fetchone()[0]
        print(f"  {t:<28} {n:>10,} 行")
    # 验证表清单
    extra = ["funnel_summary", "creator_cohort", "video_longevity"]
    for t in extra:
        n = conn.execute(text(f"SELECT COUNT(*) FROM {t}")).fetchone()[0]
        print(f"  {t:<28} {n:>10,} 行")

    # 创建 creator_pareto_view(给 /api/funnel/creator-pareto 用,避免后端复杂 groupby)
    conn.execute(text("DROP VIEW IF EXISTS creator_pareto_view"))
    conn.execute(text("""
        CREATE VIEW creator_pareto_view AS
        SELECT country, channel_title,
               DATEDIFF(MAX(trending_date), MIN(trending_date)) AS lifespan,
               COUNT(DISTINCT trending_date) AS trending_days
        FROM trending_wide
        GROUP BY country, channel_title
    """))
    conn.commit()
    print("  ✓ creator_pareto_view 已创建")
engine.dispose()

print("\n" + "=" * 60)
print("数据管道执行完毕!")
print("=" * 60)
