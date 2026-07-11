"""
端到端冒烟测试:不依赖网络端口,不依赖 httpx。
通过 ASGI 直接调用 FastAPI app,覆盖所有 22 端点。
在项目根目录执行: /opt/anaconda3/envs/DA/bin/python -m backend.smoke_test
"""
from __future__ import annotations

import json
import sys
from pathlib import Path
from inspect import signature

ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT))

from backend.main import app

# (path, query_params, expected_top_level_keys, 描述)
CHECKS = [
    ("/api/health",                                  {}, ["status"],                              "健康检查"),
    ("/api/kpi/overview",                            {"country": "GLOBAL"}, ["country", "total_videos", "median_like_ratio"], "GLOBAL KPI"),
    ("/api/kpi/overview",                            {"country": "US"},    ["country", "total_videos"],   "US KPI"),
    ("/api/categories/summary",                      {"country": "US", "limit": 5}, ["data"], "US 分类汇总"),
    ("/api/categories/share",                        {"country": "US", "top_n": 5}, ["data"],  "US 分类占比"),
    ("/api/trending/top-videos",                     {"country": "US", "category": "Music", "limit": 3}, ["data"], "US Music Top 3"),
    ("/api/tags/top",                                {"limit": 5}, ["data"], "Top 5 tag"),
    ("/api/time/heatmap",                            {"country": "US"}, ["data"], "US 发布热力图"),
    ("/api/time/weekday-distribution",               {"country": "US"}, ["data"], "US 星期分布"),
    ("/api/time/weekend-vs-weekday",                 {"country": "US"}, ["data"], "US 周末vs工作日"),
    ("/api/channels/top",                            {"country": "US", "limit": 5}, ["data"], "US Top 5 频道"),
    ("/api/channels/scatter",                        {"country": "US", "limit": 10}, ["data"], "US 频道散点"),
    ("/api/engagement/distribution",                 {"country": "US"}, ["data"], "US 互动率分布"),
    ("/api/engagement/country-comparison",           {}, ["data"], "10 国互动率对比"),
    ("/api/engagement/scatter",                      {"country": "US", "limit": 10}, ["data"], "US 互动率散点"),
    ("/api/rootcause/snapshot",                      {}, ["delta_pct", "current_like_ratio", "prev_like_ratio"], "RootCause 快照"),
    ("/api/rootcause/creator-activity",              {}, ["current_week", "compare_week"], "RootCause 创作者活跃度"),
    ("/api/rootcause/controversial-videos",          {}, ["data"], "RootCause 争议话题"),
    ("/api/rootcause/sci-tech-top-videos",           {}, ["data"], "RootCause Sci/Tech Top"),
    ("/api/data/videos",                             {"country": "US", "page": 1, "page_size": 3}, ["data", "total", "page", "page_size", "total_pages"], "明细表分页"),
    ("/api/data/videos",                             {"keyword": "trump", "page": 1, "page_size": 3}, ["data"], "明细表关键词搜索"),
    ("/api/filters/countries",                       {}, ["data"], "国家下拉"),
    ("/api/filters/categories",                      {}, ["data"], "分类下拉"),
    ("/api/filters/date-range",                      {}, ["mn", "mx"], "日期范围"),
]


def call_endpoint(path: str, params: dict):
    """用 ASGI scope 直接调用端点,无需 TestClient/httpx"""
    from urllib.parse import urlencode
    scope = {
        "type": "http",
        "asgi": {"version": "3.0"},
        "http_version": "1.1",
        "method": "GET",
        "scheme": "http",
        "path": path,
        "raw_path": path.encode(),
        "query_string": urlencode(params, doseq=True).encode(),
        "headers": [(b"host", b"test")],
        "client": ("test", 5000),
        "server": ("test", 80),
    }
    body_chunks = []
    status_holder = {"code": 0, "headers": []}

    async def receive():
        return {"type": "http.request", "body": b"", "more_body": False}

    async def send(msg):
        if msg["type"] == "http.response.start":
            status_holder["code"] = msg["status"]
            status_holder["headers"] = msg.get("headers", [])
        elif msg["type"] == "http.response.body":
            body_chunks.append(msg.get("body", b""))

    import asyncio
    asyncio.run(app(scope, receive, send))
    raw = b"".join(body_chunks).decode("utf-8", errors="replace")
    return status_holder["code"], raw


failures = []
print("=" * 70)
print(f"开始冒烟测试: {len(CHECKS)} 个端点")
print("=" * 70)

for path, params, expected_keys, desc in CHECKS:
    try:
        code, raw = call_endpoint(path, params)
        if code != 200:
            failures.append((path, f"HTTP {code}", raw[:200]))
            print(f"  ✗ {desc:<32} {path}  -> HTTP {code}")
            continue
        try:
            body = json.loads(raw)
        except json.JSONDecodeError as e:
            failures.append((path, f"JSON parse: {e}", raw[:200]))
            print(f"  ✗ {desc:<32} {path}  -> JSON 解析失败: {e}")
            continue
        if isinstance(body, dict):
            missing = [k for k in expected_keys if k not in body]
        else:
            missing = ["(non-dict body)"]
        if missing:
            failures.append((path, f"missing keys: {missing}", ""))
            print(f"  ✗ {desc:<32} {path}  -> missing {missing}")
        else:
            sample = json.dumps(body, default=str, ensure_ascii=False)
            if len(sample) > 100:
                sample = sample[:100] + "..."
            print(f"  ✓ {desc:<32} {path}  -> {sample}")
    except Exception as e:
        failures.append((path, f"{type(e).__name__}: {e}", ""))
        print(f"  ✗ {desc:<32} {path}  -> {type(e).__name__}: {e}")

print("=" * 70)
if failures:
    print(f"失败: {len(failures)}/{len(CHECKS)}")
    for p, why, _ in failures:
        print(f"  - {p}: {why}")
    sys.exit(1)
else:
    print(f"全部通过: {len(CHECKS)}/{len(CHECKS)} ✓")
