"""
漏斗可行性探针:用真实数据算 5 步转化率(Global 维度)
跑一次,看漏斗 A 真实数字,再决定是否做
"""
import os
from pathlib import Path

import pymysql
import pandas as pd

# 读 .env(同 data_pipeline.py 的极简解析,避免引入 python-dotenv)
_env_path = Path(__file__).parent.parent / ".env"
if _env_path.exists():
    for _line in _env_path.read_text(encoding="utf-8").splitlines():
        _line = _line.strip()
        if not _line or _line.startswith("#") or "=" not in _line:
            continue
        _k, _v = _line.split("=", 1)
        os.environ.setdefault(_k.strip(), _v.strip())

conn = pymysql.connect(
    host=os.getenv("MYSQL_HOST", "127.0.0.1"),
    port=int(os.getenv("MYSQL_PORT", "3306")),
    user=os.getenv("MYSQL_USER", "root"),
    password=os.getenv("MYSQL_PASSWORD", ""),
    database=os.getenv("MYSQL_DB", "youtube_dashboard"),
    charset="utf8mb4",
)
df = pd.read_sql("""
    SELECT country, category_name, views, likes, comment_count,
           like_ratio, comment_ratio, ratings_disabled, comments_disabled
    FROM trending_wide
""", conn)
conn.close()

print(f"总行数: {len(df):,}\n")

# ============== 漏斗 A: 5 步转化 ==============
s1 = len(df)                                              # 上榜
s2 = (df['views'] > 0).sum()                              # 有播放
s3 = (df['likes'] > 0).sum()                              # 有点赞
s4 = df['comment_count'].notna() & (df['comment_count'] > 0)  # 有评论
s4_count = s4.sum()
s5 = (df['like_ratio'] > 0.03).sum()                      # 高互动(>3%)

def pct(n, d):
    return f"{n:>10,}  ({n/d*100:5.1f}%)"

print("=" * 60)
print("漏斗 A: 上榜视频的互动逐级转化 (Global,全部 10 国)")
print("=" * 60)
print(f"  Step 1  上榜(行)            {pct(s1, s1)}")
print(f"  Step 2  获得播放(views>0)    {pct(s2, s1)}")
print(f"  Step 3  获得点赞(likes>0)    {pct(s3, s1)}")
print(f"  Step 4  获得评论(comment>0)  {pct(s4_count, s1)}")
print(f"  Step 5  高互动(>3%点赞率)   {pct(s5, s1)}")
print()
print(f"  步进转化率:")
print(f"    上榜 → 播放:    {s2/s1*100:.1f}%")
print(f"    播放 → 点赞:    {s3/s2*100:.1f}%")
print(f"    点赞 → 评论:    {s4_count/s3*100:.1f}%")
print(f"    评论 → 高互动:  {s5/s4_count*100:.1f}%")

# ============== 漏斗 A 按分类切片 ==============
print("\n" + "=" * 60)
print("漏斗 A 按分类切片: Step 1 → Step 4 转化率(评论转化最弱项)")
print("=" * 60)
funnel_by_cat = df.groupby('category_name').apply(
    lambda g: pd.Series({
        '上榜': len(g),
        '有评论': (g['comment_count'].notna() & (g['comment_count'] > 0)).sum(),
        '评论转化率': (g['comment_count'].notna() & (g['comment_count'] > 0)).mean() * 100,
        '高互动率': (g['like_ratio'] > 0.03).mean() * 100,
    })
).round(2).sort_values('评论转化率', ascending=False)
print(funnel_by_cat.head(15).to_string())

# ============== 漏斗 A 按国家切片 ==============
print("\n" + "=" * 60)
print("漏斗 A 按国家切片")
print("=" * 60)
funnel_by_country = df.groupby('country').apply(
    lambda g: pd.Series({
        '上榜': len(g),
        '有评论': (g['comment_count'].notna() & (g['comment_count'] > 0)).sum(),
        '评论转化率': (g['comment_count'].notna() & (g['comment_count'] > 0)).mean() * 100,
    })
).round(2).sort_values('评论转化率', ascending=False)
print(funnel_by_country.to_string())

# ============== 漏斗 B: 创作者留存 ==============
print("\n" + "=" * 60)
print("漏斗 B: 创作者留存(基于首次上榜后的复上榜率)")
print("=" * 60)
conn = pymysql.connect(
    host=os.getenv("MYSQL_HOST", "127.0.0.1"),
    port=int(os.getenv("MYSQL_PORT", "3306")),
    user=os.getenv("MYSQL_USER", "root"),
    password=os.getenv("MYSQL_PASSWORD", ""),
    database=os.getenv("MYSQL_DB", "youtube_dashboard"),
    charset="utf8mb4",
)
ch_df = pd.read_sql("""
    SELECT country, channel_title, trending_date
    FROM trending_wide
""", conn)
conn.close()
ch_df['trending_date'] = pd.to_datetime(ch_df['trending_date'])

# 每个 (country, channel) 的 first/last/span
ch_agg = ch_df.groupby(['country', 'channel_title']).agg(
    first=('trending_date', 'min'),
    last=('trending_date', 'max'),
    days=('trending_date', 'nunique'),
).reset_index()
ch_agg['lifespan'] = (ch_agg['last'] - ch_agg['first']).dt.days

# 留存定义:从首次上榜算起,N 天内是否复上榜
NEW_ENTRANTS = ch_agg[ch_agg['days'] == 1]  # 只上榜过 1 天的 = 纯新创作者
print(f"  历史上榜创作者(去重):     {len(ch_agg):>8,}")
print(f"  仅上榜 1 次的创作者(新手): {len(NEW_ENTRANTS):>8,} ({len(NEW_ENTRANTS)/len(ch_agg)*100:.1f}%)")
print(f"  上榜 >=4 次(腰部+):        {(ch_agg['days'] >= 4).sum():>8,} ({(ch_agg['days'] >= 4).sum()/len(ch_agg)*100:.1f}%)")
print(f"  上榜 >=10 次(头部):        {(ch_agg['days'] >= 10).sum():>8,} ({(ch_agg['days'] >= 10).sum()/len(ch_agg)*100:.1f}%)")
print(f"  持续活跃(span>=90 天):     {(ch_agg['lifespan'] >= 90).sum():>8,} ({(ch_agg['lifespan'] >= 90).sum()/len(ch_agg)*100:.1f}%)")

# 帕累托:头部 1% 创作者贡献多少 video
sorted_days = ch_agg.sort_values('days', ascending=False).reset_index(drop=True)
sorted_days['cum_video_pct'] = sorted_days['days'].cumsum() / sorted_days['days'].sum() * 100
sorted_days['cum_creator_pct'] = (sorted_days.index + 1) / len(sorted_days) * 100
top1 = sorted_days[sorted_days['cum_creator_pct'] <= 1]
if len(top1) > 0:
    top1_video_pct = top1['days'].sum() / sorted_days['days'].sum() * 100
    print(f"\n  头部 1% 创作者贡献 video(在榜天数)比例: {top1_video_pct:.1f}%")

# ============== 漏斗 C: 视频保鲜期 ==============
print("\n" + "=" * 60)
print("漏斗 C: 视频'保鲜期'(在榜天数分布)")
print("=" * 60)
vid_agg = ch_df.groupby(['country', 'video_id']).agg(
    days=('trending_date', 'nunique'),
    first=('trending_date', 'min'),
    last=('trending_date', 'max'),
).reset_index()
print(f"  去重 video 数: {len(vid_agg):,}")
buckets = [
    ('1 天',     (vid_agg['days'] == 1).sum()),
    ('2-3 天',   ((vid_agg['days'] >= 2) & (vid_agg['days'] <= 3)).sum()),
    ('4-7 天',   ((vid_agg['days'] >= 4) & (vid_agg['days'] <= 7)).sum()),
    ('8-14 天',  ((vid_agg['days'] >= 8) & (vid_agg['days'] <= 14)).sum()),
    ('15-30 天', ((vid_agg['days'] >= 15) & (vid_agg['days'] <= 30)).sum()),
    ('30+ 天',   (vid_agg['days'] > 30).sum()),
]
for label, n in buckets:
    pct = n / len(vid_agg) * 100
    bar = '█' * int(pct / 2)
    print(f"  {label:>8}: {n:>7,} ({pct:5.1f}%) {bar}")
