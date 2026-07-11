"""
漏斗可行性探针 (CSV 版,无需 MySQL)
跑一次,看漏斗真实数字,再决定是否做
"""
import json
import warnings
from pathlib import Path
warnings.filterwarnings('ignore')

import pandas as pd
import numpy as np

ROOT = Path(__file__).parent.parent
DATA = ROOT / 'data'
COUNTRIES = ['US', 'GB', 'DE', 'FR', 'CA', 'IN', 'JP', 'KR', 'MX', 'RU']

dfs = []
for c in COUNTRIES:
    df = pd.read_csv(DATA / f'{c}videos.csv',
                     encoding='utf-8', encoding_errors='replace',
                     usecols=['video_id', 'trending_date', 'title', 'channel_title',
                              'category_id', 'publish_time', 'tags',
                              'views', 'likes', 'dislikes', 'comment_count',
                              'comments_disabled', 'ratings_disabled',
                              'video_error_or_removed'])
    df['country'] = c
    df['trending_date'] = pd.to_datetime(df['trending_date'], format='%y.%d.%m')
    df = df[~df['video_error_or_removed'].astype(bool)]
    if c == 'JP':
        df = df[df['category_id'] != 29]
    dfs.append(df)

df = pd.concat(dfs, ignore_index=True)

# 关闭评论/评分的字段置 NaN
df.loc[df['comments_disabled'].astype(bool), 'comment_count'] = np.nan
df.loc[df['ratings_disabled'].astype(bool), ['likes', 'dislikes']] = np.nan, np.nan
df['like_ratio'] = df['likes'] / df['views'].replace(0, np.nan)

# 加载分类名
cat_maps = {}
for c in COUNTRIES:
    with open(DATA / f'{c}_category_id.json', encoding='utf-8') as f:
        d = json.load(f)
    cat_maps[c] = {int(i['id']): i['snippet']['title'] for i in d['items']}
df['category_name'] = df.apply(
    lambda r: cat_maps.get(r['country'], {}).get(r['category_id'], 'Unknown'), axis=1
)

print(f"总行数: {len(df):,}\n")

# ============== 漏斗 A: 5 步转化 ==============
s1 = len(df)
s2 = (df['views'] > 0).sum()
s3 = (df['likes'] > 0).sum()
s4_count = (df['comment_count'].notna() & (df['comment_count'] > 0)).sum()
s5 = (df['like_ratio'] > 0.03).sum()

def pct(n, d):
    return f"{n:>10,}  ({n/d*100:5.1f}%)"

print("=" * 70)
print("漏斗 A: 上榜视频的互动逐级转化 (Global, 全部 10 国)")
print("=" * 70)
print(f"  Step 1  上榜(行)            {pct(s1, s1)}")
print(f"  Step 2  获得播放(views>0)    {pct(s2, s1)}")
print(f"  Step 3  获得点赞(likes>0)    {pct(s3, s1)}")
print(f"  Step 4  获得评论(comment>0)  {pct(s4_count, s1)}")
print(f"  Step 5  高互动(>3%点赞率)   {pct(s5, s1)}")
print()
print(f"  步进转化率:")
print(f"    上榜 → 播放:    {s2/s1*100:.1f}%   (流失 {1-s2/s1*100:.1f}%)")
print(f"    播放 → 点赞:    {s3/s2*100:.1f}%   (流失 {1-s3/s2*100:.1f}%)")
print(f"    点赞 → 评论:    {s4_count/s3*100:.1f}%   (流失 {1-s4_count/s3*100:.1f}%)  ← 关键瓶颈")
print(f"    评论 → 高互动:  {s5/s4_count*100:.1f}%   (流失 {1-s5/s4_count*100:.1f}%)")

# ============== 漏斗 A 按分类切片 ==============
print("\n" + "=" * 70)
print("漏斗 A 按分类切片:评论转化率 + 高互动率(各分类的转化效率)")
print("=" * 70)
funnel_by_cat = df.groupby('category_name').apply(
    lambda g: pd.Series({
        '上榜': len(g),
        '有评论率%': round((g['comment_count'].notna() & (g['comment_count'] > 0)).mean() * 100, 1),
        '高互动率%': round((g['like_ratio'] > 0.03).mean() * 100, 1),
    })
).sort_values('有评论率%', ascending=False)
print(funnel_by_cat.to_string())

# ============== 漏斗 A 按国家切片 ==============
print("\n" + "=" * 70)
print("漏斗 A 按国家切片")
print("=" * 70)
funnel_by_country = df.groupby('country').apply(
    lambda g: pd.Series({
        '上榜': len(g),
        '有评论率%': round((g['comment_count'].notna() & (g['comment_count'] > 0)).mean() * 100, 1),
        '高互动率%': round((g['like_ratio'] > 0.03).mean() * 100, 1),
    })
).sort_values('有评论率%', ascending=False)
print(funnel_by_country.to_string())

# ============== 漏斗 B: 创作者留存 ==============
print("\n" + "=" * 70)
print("漏斗 B: 创作者活跃度分群(基于上榜次数)")
print("=" * 70)
ch_agg = df.groupby(['country', 'channel_title']).agg(
    days=('trending_date', 'nunique'),
    first=('trending_date', 'min'),
    last=('trending_date', 'max'),
).reset_index()
ch_agg['lifespan'] = (ch_agg['last'] - ch_agg['first']).dt.days

print(f"  历史上榜创作者(去重):           {len(ch_agg):>7,}")
print(f"  一次性上榜(1 天):               {(ch_agg['days'] == 1).sum():>7,}  ({(ch_agg['days'] == 1).sum()/len(ch_agg)*100:.1f}%)  ← 流失漏斗最大处")
print(f"  上榜 2-3 次(新手):              {((ch_agg['days'] >= 2) & (ch_agg['days'] <= 3)).sum():>7,}  ({((ch_agg['days'] >= 2) & (ch_agg['days'] <= 3)).sum()/len(ch_agg)*100:.1f}%)")
print(f"  上榜 4-9 次(腰部):              {((ch_agg['days'] >= 4) & (ch_agg['days'] <= 9)).sum():>7,}  ({((ch_agg['days'] >= 4) & (ch_agg['days'] <= 9)).sum()/len(ch_agg)*100:.1f}%)")
print(f"  上榜 10+ 次(头部):              {(ch_agg['days'] >= 10).sum():>7,}  ({(ch_agg['days'] >= 10).sum()/len(ch_agg)*100:.1f}%)")
print(f"  长寿创作者(lifespan>=90 天):    {(ch_agg['lifespan'] >= 90).sum():>7,}  ({(ch_agg['lifespan'] >= 90).sum()/len(ch_agg)*100:.1f}%)")

# 帕累托
sorted_days = ch_agg.sort_values('days', ascending=False).reset_index(drop=True)
sorted_days['cum_video_pct'] = sorted_days['days'].cumsum() / sorted_days['days'].sum() * 100
sorted_days['cum_creator_pct'] = (sorted_days.index + 1) / len(sorted_days) * 100
top1 = sorted_days[sorted_days['cum_creator_pct'] <= 1]
if len(top1) > 0:
    top1_video_pct = top1['days'].sum() / sorted_days['days'].sum() * 100
    print(f"\n  帕累托:头部 1% 创作者贡献 video(在榜天数): {top1_video_pct:.1f}%")
top10 = sorted_days[sorted_days['cum_creator_pct'] <= 10]
top10_video_pct = top10['days'].sum() / sorted_days['days'].sum() * 100
print(f"  帕累托:头部 10% 创作者贡献 video:           {top10_video_pct:.1f}%")

# ============== 漏斗 C: 视频保鲜期 ==============
print("\n" + "=" * 70)
print("漏斗 C: 视频'保鲜期'(在榜天数分布)")
print("=" * 70)
vid_agg = df.groupby(['country', 'video_id']).agg(
    days=('trending_date', 'nunique'),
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
    p = n / len(vid_agg) * 100
    bar = '█' * int(p / 2)
    print(f"  {label:>8}: {n:>7,} ({p:5.1f}%) {bar}")

print(f"\n  保鲜期分类对比(中位在榜天数):")
for cat in ['Music', 'Gaming', 'Entertainment', 'Science & Technology',
            'News & Politics', 'Sports', 'Comedy', 'Howto & Style']:
    sub = vid_agg.merge(df[['country', 'video_id', 'category_name']].drop_duplicates(['country', 'video_id']),
                        on=['country', 'video_id'], how='left')
    sub_cat = sub[sub['category_name'] == cat]
    if len(sub_cat) > 0:
        med = sub_cat['days'].median()
        print(f"    {cat:25s} 中位 {med:.1f} 天  (n={len(sub_cat):,})")
