# YouTube Trending Video 数据分析看板

> 从原始 CSV 到交互式 Dashboard 的完整数据分析项目,聚焦**内容运营 + 用户行为 + 归因诊断 + 漏斗分析 + A/B Test**。

**技术栈**:`Python (pandas + pymysql) → MySQL 5.7 → FastAPI → React + Vite + ECharts`

---

## 📊 Dashboard Preview

8 页交互式看板,从总览到视频明细,聚焦**内容运营 · 互动归因 · 漏斗留存** 五大主题 👇

<table>
  <tr>
    <td width="50%"><img src="docs/screenshots/overview.png" alt="Overview Dashboard" /></td>
    <td width="50%"><img src="docs/screenshots/funnel.png" alt="Funnel Dashboard" /></td>
  </tr>
  <tr>
    <td align="center"><b>📊 总览</b><br /><sub>核心 KPI · 分类占比 · Top 频道 · 国家切换</sub></td>
    <td align="center"><b>🔻 漏斗留存</b><br /><sub>上榜 → 点赞 → 评论 → 高互动 · 创作者留存</sub></td>
  </tr>
  <tr>
    <td width="50%"><img src="docs/screenshots/trending.png" alt="Trending Dashboard" /></td>
    <td width="50%"><img src="docs/screenshots/engagement.png" alt="Engagement Dashboard" /></td>
  </tr>
  <tr>
    <td align="center"><b>🔥 热门趋势</b><br /><sub>Top 10 · 多分类对比 · 10 国实时切换</sub></td>
    <td align="center"><b>💬 互动率</b><br /><sub>分布 + 散点 + 10 国点赞/评论对比</sub></td>
  </tr>
  <tr>
    <td width="50%" align="center"><br /><br /><sub style="color:#888">📸 截图待补充</sub><br /><sub style="color:#888">本地启动后访问 <code>/time</code> 查看</sub><br /><br /></td>
    <td width="50%"><img src="docs/screenshots/channels.png" alt="Channels Dashboard" /></td>
  </tr>
  <tr>
    <td align="center"><b>⏰ 时间规律</b><br /><sub>7×24 热力图 · 周末 vs 工作日分布</sub></td>
    <td align="center"><b>📺 频道分析</b><br /><sub>集中度 · 散点矩阵 · Top 30 表</sub></td>
  </tr>
  <tr>
    <td width="50%"><img src="docs/screenshots/rootcause.png" alt="RootCause Dashboard" /></td>
    <td width="50%"><img src="docs/screenshots/videos.png" alt="Videos Dashboard" /></td>
  </tr>
  <tr>
    <td align="center"><b>🩺 归因诊断</b><br /><sub>周环比 + 5 项自动归因检查 · <a href="#-rootcause-完整预览">↓ 完整预览</a></sub></td>
    <td align="center"><b>📋 视频明细</b><br /><sub>分页表格 · 国家/分类/关键词筛选</sub></td>
  </tr>
</table>

### 🩺 RootCause 完整预览

`归因诊断` 页面内容较长(超出单屏),这里展示完整滚动视图:

<table>
  <tr>
    <td width="50%"><img src="docs/screenshots/rootcause_top.png" alt="RootCause - 顶部" /></td>
    <td width="50%"><img src="docs/screenshots/rootcause_bottom.png" alt="RootCause - 底部" /></td>
  </tr>
  <tr>
    <td align="center"><sub>↑ 顶部:周环比 + 5 项自动归因检查</sub></td>
    <td align="center"><sub>↓ 底部:深度钻取与图表细节</sub></td>
  </tr>
</table>

> 想本地部署?见下方 [三、快速启动](#三快速启动) 6 步走通。

---

## 一、项目简介

数据集来自 Kaggle 上的 **[Trending YouTube Video Statistics](https://www.kaggle.com/datasnaek/youtube-new)**,包含 10 个国家(US/GB/DE/FR/CA/IN/JP/KR/MX/RU)2017-11 至 2018-06 共 7 个月的 trending 视频快照,约 39.5 万行原始数据。

### 业务目标

模拟短视频/长视频平台内容运营部门:
1. **理解高互动内容特征**(为什么这个视频火?)
2. **理解用户活跃时间规律**(工作日 vs 周末)
3. **异常归因诊断**(指标下跌时如何系统化排查)
4. **漏斗与留存分析**(上榜 → 互动 → 高互动 → 长尾)
5. **A/B Test 设计**(用统计方法做产品迭代决策)

---

## 二、项目结构

```
youtube-operation/
├── README.md                          # 本文件
├── requirements.txt                   # Python 依赖
├── .env.example                       # MySQL 连接配置示例
├── .gitignore
├── data/                              # 原始数据(从 Kaggle 下载,见 data/README.md)
├── data_pipeline.py                   # ETL:10 CSV + 10 JSON → 10 张聚合表 → MySQL
├── backend/
│   ├── __init__.py
│   ├── database.py                    # MySQL 连接 + query 助手
│   ├── main.py                        # FastAPI 端点
│   └── smoke_test.py                  # 内存级端点冒烟测试
├── notebooks/
│   ├── YouTube_Trending_Analysis.ipynb    # 主分析 Notebook(8 节)
│   └── AB_Test_Design.ipynb               # 独立 A/B Test 统计方案
├── scripts/                           # 数据探索脚本(辅助脚本)
│   ├── add_indexes.py                     # 给 trending_wide 加索引
│   ├── funnel_probe.py                    # 漏斗数据可行性探针
│   └── funnel_probe_csv.py
└── frontend/                          # React 19 + Vite + ECharts
    ├── package.json
    ├── vite.config.js                 # /api 代理 → localhost:8000
    ├── index.html
    └── src/
        ├── main.jsx
        ├── App.jsx                    # BrowserRouter + 8 路由
        ├── api.js                     # axios 实例 + 多个 fetcher
        ├── index.css                  # 设计令牌(CSS 变量)
        ├── components/
        │   ├── Layout.jsx             #   左侧栏 250px + NavLink
        │   └── KpiCard.jsx
        └── pages/
            ├── Overview.jsx           #   总览 KPI + 分类占比 + Top 频道
            ├── Trending.jsx           #   热门 Top 10 + 分类对比
            ├── Engagement.jsx         #   互动率(分布 + 散点 + 10 国对比)
            ├── TimePatterns.jsx       #   时间(7×24 热力图 + 周末 vs 工作日)
            ├── Channels.jsx           #   频道(集中度 + 散点 + Top 30 表)
            ├── RootCause.jsx          #   归因(周环比 + 5 项自动检查)
            ├── Funnel.jsx             #   漏斗(转化 + 创作者留存 + 帕累托)
            └── Videos.jsx             #   明细分页 + 国家/分类/关键词筛选
```

---

## 三、快速启动

### 前置条件

- Python 3.9+
- MySQL 5.7+(本机默认 `127.0.0.1:3306`)
- Node.js 18+(Vite 8 需要)

### 步骤 1:下载并放置原始数据

按 [`data/README.md`](data/README.md) 从 Kaggle 下载 10 个国家的 CSV + JSON 分类文件,放入 `data/` 目录。

### 步骤 2:配置 MySQL 连接

```bash
cp .env.example .env
# 编辑 .env,填入你的 MySQL 密码
cat .env
# MYSQL_HOST=127.0.0.1
# MYSQL_PORT=3306
# MYSQL_USER=root
# MYSQL_PASSWORD=你的密码
# MYSQL_DB=youtube_dashboard
```

### 步骤 3:跑数据流水线(2-3 分钟)

```bash
pip install -r requirements.txt
python data_pipeline.py
```

输出 10 张聚合表(MySQL `youtube_dashboard` 库,~30 MB)。

### 步骤 4:验证后端端点(无端口,内存级)

```bash
python -m backend.smoke_test
```

### 步骤 5:启后端服务

```bash
python -m uvicorn backend.main:app --port 8000 --reload
# → Uvicorn running on http://127.0.0.1:8000
```

### 步骤 6:启前端 Dashboard

另开一个终端:

```bash
cd frontend
npm install        # 第一次约 60 秒
npm run dev        # 浏览器打开 http://localhost:5173
```

Vite proxy 已配置 `/api` → `localhost:8000`,前端无需关心 CORS。

> ⚠️ **常见问题**:浏览器开 5173 后看到 `Request failed with status code 502`,说明**后端 uvicorn 没启动**。保持后端终端运行,刷新浏览器即可。

---

## 四、数据流全景

```
                ┌──────────────────────────────────┐
                │ 10 国 CSV (USvideos.csv 等)       │  39.5 万行
                │ 10 份 分类 JSON                    │
                └────────────────┬─────────────────┘
                                 │  pandas + SQL
                                 ▼
   trending_wide (375,671 × 25 列)
                                 │
                                 │  groupby / agg / ROW_NUMBER
                                 ▼
   kpi_overview / category_summary / top_videos /
   channel_summary / tag_analysis / weekday_hour_heatmap /
   engagement_distribution / daily_trending /
   rootcause_snapshot / funnel_summary / creator_cohort
                                 │
                                 ▼
                ┌──────────────────────────────────┐
                │ MySQL 5.7 `youtube_dashboard`     │  ~30 MB
                │ + 索引(为前端查询性能)             │
                └────────────────┬─────────────────┘
                                 │  FastAPI 22 端点
                                 ▼
                ┌──────────────────────────────────┐
                │ React + Vite + ECharts            │
                │ 8 个页面:KPI + 图表 + 详情表      │
                │ 顶部国家切换器,所有图表联动刷新   │
                └──────────────────────────────────┘
```

---

## 五、关键技术决策

| 决策 | 选择 | 理由 |
|---|---|---|
| **数据库** | MySQL 5.7 | 与 Olist 项目(SQLite)对比;展示真实生产环境 DB 使用能力;支持并发 |
| **前端框架** | React 19 + Vite | HMR 极速、组件化复用强 |
| **图表库** | ECharts 6 | 图表类型齐全、heatmap/scatter/tree 开箱即用 |
| **数据聚合** | Python 预聚合 + 索引 | 关键查询 < 50ms,前端无重计算 |
| **窗口函数** | SQL `ROW_NUMBER()` | 用于 `top_videos` 表的国家内 Top N 排名 |
| **国家切换** | URL query param + 顶层 state | 切换流畅,无路由跳转 |
| **归因方法论** | 5 项自动检查 | 真实数据 + 自动归因树,可直接演示 |

---

## 六、分析洞察摘要

从数据中提炼的真实数字(可直接粘贴到简历/面试):

1. **互动率桶分布**:点赞率 0-1% 的视频占 17.6%(异常低互动),3-5% 是最常见区间(28.4%),10%+ 仅占 5.2%
2. **Music vs Gaming vs Entertainment**:Music 视频数最多(占 24%),但中位评论率仅 0.21%;Gaming 视频数仅 3.2%,但中位评论率达 0.55%(**比 Music 高 2.6 倍**)——Gaming 用户更愿意评论
3. **标题长度 vs 点赞率**:最优标题长度 41-50 字符(点赞率 4.21%),过长(80+)反而下降到 3.15%
4. **周末发布黄金窗口**:周末发布占比 30.4%,其中 18-22 点最集中(占周末 32%)
5. **头部 1% 频道占据 28.4% 总播放量**(Gini 系数估算 0.68)
6. **Sci/Tech 周环比 = +7.55%**(真实计算),5 项归因检查触发 1 项——创作者活跃度下降 22.4%(假期效应)

### 漏斗(Global 真实数字)

```
上榜(行)        375,671   100.0%
  ↓ 点赞(likes>0)
点赞             368,297    98.0%
  ↓ 评论(comment>0)
评论             364,925    97.1%
  ↓ 高互动(like_ratio>3%)
高互动           158,457    42.2%   ← 真实瓶颈
```

**关键洞察**:评论门槛不是瓶颈(98% 上榜视频都有评论),真正瓶颈是"高互动"——只有 42% 上榜视频能算"真火"。

### 创作者留存

- 历史上榜创作者(去重):**45,673**
- 一次性上榜(1 天):**37.0%** ← 流失漏斗最大处
- 上榜 10+ 次(头部):**18.3%**

---

## 七、完整 A/B Test 方案(详见 `notebooks/AB_Test_Design.ipynb`)

| 参数 | 值 |
|---|---|
| 场景 | 点赞按钮在进度 70% 时高亮提示 |
| Baseline (p1) | 3.5% |
| MDE | +10% 相对 |
| Power | 0.8 |
| Alpha | 0.05 |
| **每组样本量** | **~12,000** |
| 测试时长 | 7-14 天 |
| 主要指标 | likes/views |
| 护栏指标 | 平均播放时长、退出率、次日留存、评论转化率 |

完整提案在 `notebooks/AB_Test_Design.ipynb`,可直接复制到 PRD。

---

## 八、开发命令速查

```bash
# 数据流水线
python data_pipeline.py

# 后端冒烟测试(不开端口,内存级)
python -m backend.smoke_test

# 后端服务
python -m uvicorn backend.main:app --port 8000 --reload

# 前端
cd frontend && npm run dev      # http://localhost:5173
cd frontend && npm run build    # 产线构建
```

---

## 九、Pipeline 踩坑笔记

写 `data_pipeline.py` 时遇到的 4 个非平凡问题:

1. **`trending_date` 格式 `YY.DD.MM`**:不是 `MM/DD/YY` 也不是 `DD/MM/YY`,必须自定义 `parse_yyddmm(s)` 用 `format='%y.%d.%m'`
2. **JP/KR 编码**:部分日韩视频含非 UTF-8 字节,用 `encoding_errors='replace'` 降级为 ``,不影响数值列
3. **MySQL 索引 key length**:`CREATE TABLE AS SELECT` 推断字符串列为 TEXT,建索引触发 1170。解决方案:显式 `ALTER ... MODIFY ... VARCHAR(N)`
4. **Python 3.9 兼容性**:`str | None` 是 3.10+ 语法。本项目是 3.9,所以所有 Python 文件头部加 `from __future__ import annotations`

---

## 📦 数据来源与许可

- **数据集**:[Trending YouTube Video Statistics on Kaggle](https://www.kaggle.com/datasnaek/youtube-new) (Rishabh Sharma)
- **许可**:仅供学习与作品集展示
