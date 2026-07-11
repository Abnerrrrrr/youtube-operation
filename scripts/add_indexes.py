"""
给 trending_wide 主表加索引(加速前端 3 个慢查询)
不重跑整个流水线,只增量加索引。
"""
import os
import pymysql
from pathlib import Path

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
    charset="utf8mb4", autocommit=True,
)
cur = conn.cursor()
for ddl in [
    "CREATE INDEX idx_tw_country_cat ON trending_wide(country, category_name(60))",
    "CREATE INDEX idx_tw_country_views ON trending_wide(country, views)",
    "CREATE INDEX idx_tw_country_vid_date ON trending_wide(country, video_id, trending_date)",
]:
    try:
        cur.execute(ddl)
        print('  ✓', ddl[:70])
    except Exception as e:
        print('  (跳过)', e.__class__.__name__, str(e)[:80])
print('索引建立完成。')
