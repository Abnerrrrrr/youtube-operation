import { useEffect, useState } from 'react';
import ReactECharts from 'echarts-for-react';
import KpiCard from '../components/KpiCard';
import {
    fetchFunnelOverall,
    fetchFunnelByDimension,
    fetchCreatorCohort,
    fetchCreatorPareto,
    fetchVideoLongevity,
    fetchCountryOptions,
} from '../api';

const COLORS = ['#4f46e5', '#10b981', '#f59e0b', '#ef4444', '#3b82f6', '#8b5cf6', '#ec4899', '#14b8a6', '#f97316', '#94a3b8'];

export default function Funnel() {
    const [country, setCountry] = useState('GLOBAL');
    const [countries, setCountries] = useState(['GLOBAL']);
    const [overall, setOverall] = useState(null);
    const [byCategory, setByCategory] = useState([]);
    const [cohort, setCohort] = useState([]);
    const [pareto, setPareto] = useState({ data: [], head1_pct: 0, head10_pct: 0 });
    const [longevity, setLongevity] = useState([]);
    const [loading, setLoading] = useState(true);
    const [err, setErr] = useState('');

    useEffect(() => {
        fetchCountryOptions().then(d => setCountries(['GLOBAL', ...d.data.filter(c => c !== 'GLOBAL')]));
    }, []);

    useEffect(() => {
        setLoading(true); setErr('');
        Promise.all([
            fetchFunnelOverall(country),
            fetchFunnelByDimension(country, 'category'),
            fetchCreatorCohort(country),
            fetchCreatorPareto(country, 30),
            fetchVideoLongevity(country),
        ]).then(([o, c, co, p, l]) => {
            setOverall(o);
            setByCategory(c.data || []);
            setCohort(co.data || []);
            setPareto(p);
            setLongevity(l.data || []);
        }).catch(e => setErr(e.message))
          .finally(() => setLoading(false));
    }, [country]);

    if (loading) return <div className="loading">加载中...</div>;
    if (err) return <div className="error-msg">{err}</div>;
    if (!overall) return <div className="loading">无漏斗数据</div>;

    // ====== KPI 卡片 ======
    const c = overall.conversions;
    const overallHighEng = overall.steps[4].value / overall.steps[0].value;

    // ====== 漏斗图(ECharts funnel) ======
    const funnelOption = {
        tooltip: {
            trigger: 'item',
            formatter: p => `<b>${p.name}</b><br>${p.value.toLocaleString()} 行<br>占比 ${p.percent}%`,
        },
        series: [{
            type: 'funnel',
            left: '10%', right: '10%', top: 20, bottom: 20,
            width: '80%',
            min: 0, max: overall.steps[0].value,
            sort: 'descending', gap: 4,
            label: { show: true, position: 'inside', formatter: '{b}\n{c}' },
            labelLine: { show: false },
            itemStyle: { borderColor: '#fff', borderWidth: 2 },
            color: ['#4f46e5', '#3b82f6', '#10b981', '#f59e0b', '#ef4444'],
            data: overall.steps.map(s => ({ name: s.name, value: s.value })),
        }],
    };

    // ====== 转化率横向条形图(每步转化效率) ======
    const convOption = {
        tooltip: { trigger: 'axis', axisPointer: { type: 'shadow' },
            formatter: p => `${p[0].name}<br>转化率: <b>${(p[0].value * 100).toFixed(2)}%</b>` },
        grid: { left: 140, right: 60, top: 20, bottom: 30 },
        xAxis: { type: 'value', max: 1, axisLabel: { formatter: '{value}' } },
        yAxis: { type: 'category',
                 data: c.map(x => `${x.from_step} → ${x.to_step}`).reverse() },
        series: [{
            type: 'bar',
            data: c.map(x => x.rate).reverse(),
            label: { show: true, position: 'right', formatter: p => `${(p.value * 100).toFixed(2)}%` },
            itemStyle: { color: (p) => p.value < 0.5 ? '#ef4444' : p.value < 0.8 ? '#f59e0b' : '#10b981', borderRadius: [0, 4, 4, 0] },
        }],
    };

    // ====== 创作者 cohort 留存曲线 ======
    const cohortOption = {
        tooltip: { trigger: 'axis' },
        legend: { data: ['7 日', '30 日', '90 日', '180 日'], top: 0 },
        grid: { left: 50, right: 30, top: 40, bottom: 60 },
        xAxis: { type: 'category', data: cohort.map(d => d.cohort_month), axisLabel: { rotate: 30 } },
        yAxis: { type: 'value', min: 0, max: 1, axisLabel: { formatter: v => `${(v * 100).toFixed(0)}%` } },
        series: [
            { name: '7 日',  type: 'line', data: cohort.map(d => d.d7),  smooth: true,
              itemStyle: { color: '#4f46e5' }, areaStyle: { opacity: 0.10 } },
            { name: '30 日', type: 'line', data: cohort.map(d => d.d30), smooth: true,
              itemStyle: { color: '#10b981' }, areaStyle: { opacity: 0.10 } },
            { name: '90 日', type: 'line', data: cohort.map(d => d.d90), smooth: true,
              itemStyle: { color: '#f59e0b' }, areaStyle: { opacity: 0.10 } },
            { name: '180 日',type: 'line', data: cohort.map(d => d.d180),smooth: true,
              itemStyle: { color: '#ef4444' }, areaStyle: { opacity: 0.10 } },
        ],
    };

    // ====== 视频保鲜期分布 ======
    const longevityOption = {
        tooltip: { trigger: 'axis', axisPointer: { type: 'shadow' } },
        grid: { left: 60, right: 30, top: 30, bottom: 30 },
        xAxis: { type: 'category', data: longevity.map(d => d.bucket) },
        yAxis: { type: 'value', axisLabel: { formatter: v => `${(v / 1000).toFixed(0)}k` } },
        series: [{
            type: 'bar',
            data: longevity.map((d, i) => ({
                value: d.video_count,
                itemStyle: { color: COLORS[i % COLORS.length], borderRadius: [4, 4, 0, 0] },
            })),
            label: { show: true, position: 'top', formatter: p => `${p.value.toLocaleString()}\n(${longevity[p.dataIndex].pct}%)` },
        }],
    };

    // ====== 创作者帕累托(前 30 名) ======
    const paretoOption = {
        tooltip: { trigger: 'axis' },
        legend: { data: ['创作者累计占比', '视频累计占比'], top: 0 },
        grid: { left: 50, right: 50, top: 40, bottom: 70 },
        xAxis: { type: 'category', data: pareto.data.map(d => d.rank), name: '头部排名' },
        yAxis: [
            { type: 'value', max: 100, axisLabel: { formatter: '{value}%' }, name: '累计%' },
        ],
        series: [
            { name: '创作者累计占比', type: 'line', smooth: true,
              data: pareto.data.map(d => d.cum_creator_pct), itemStyle: { color: '#94a3b8' } },
            { name: '视频累计占比', type: 'line', smooth: true, areaStyle: { opacity: 0.20 },
              data: pareto.data.map(d => d.cum_video_pct), itemStyle: { color: '#4f46e5' } },
        ],
    };

    // 漏斗按分类切片:评论转化率 vs 高互动率
    const byCatOption = {
        tooltip: { trigger: 'axis' },
        legend: { data: ['评论转化率', '高互动率(>3%)'], top: 0 },
        grid: { left: 60, right: 30, top: 40, bottom: 90 },
        xAxis: { type: 'category', data: byCategory.map(d => d.dim), axisLabel: { rotate: 30 } },
        yAxis: { type: 'value', max: 1, axisLabel: { formatter: v => `${(v * 100).toFixed(0)}%` } },
        series: [
            { name: '评论转化率', type: 'bar',
              data: byCategory.map(d => d.comment_rate),
              itemStyle: { color: '#4f46e5' } },
            { name: '高互动率(>3%)', type: 'bar',
              data: byCategory.map(d => d.high_engagement_rate),
              itemStyle: { color: '#f59e0b' } },
        ],
    };

    return (
        <div>
            <div className="page-header" style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-end' }}>
                <div>
                    <h1>漏斗 & 留存分析</h1>
                    <p>5 步互动转化漏斗 + 创作者 cohort 留存 + 视频保鲜期 + 帕累托</p>
                </div>
                <div className="filter-bar" style={{ margin: 0 }}>
                    <select value={country} onChange={e => setCountry(e.target.value)}>
                        {countries.map(c => <option key={c} value={c}>{c === 'GLOBAL' ? '🌍 全部国家' : c}</option>)}
                    </select>
                </div>
            </div>

            <div className="kpi-grid">
                <KpiCard label="总上榜(行)" value={overall.steps[0].value.toLocaleString()} sub="100% 起点" color="#4f46e5" />
                <KpiCard label="高互动率" value={`${(overallHighEng * 100).toFixed(1)}%`} sub="like_ratio>3%" color="#ef4444" />
                <KpiCard label="创作者头部 1%" value={`${pareto.head1_pct.toFixed(1)}%`} sub="贡献视频占比" color="#f59e0b" />
                <KpiCard label="头部 10%" value={`${pareto.head10_pct.toFixed(1)}%`} sub="贡献视频占比" color="#10b981" />
            </div>

            <div className="chart-grid">
                <div className="chart-card">
                    <h3>5 步互动转化漏斗</h3>
                    <ReactECharts option={funnelOption} style={{ height: 360 }} />
                </div>
                <div className="chart-card">
                    <h3>每步转化效率(红色 &lt; 50% 为瓶颈)</h3>
                    <ReactECharts option={convOption} style={{ height: 360 }} />
                </div>
            </div>

            <div className="chart-grid">
                <div className="chart-card">
                    <h3>创作者 cohort 留存曲线(分月入组,7/30/90/180 日)</h3>
                    <ReactECharts option={cohortOption} style={{ height: 360 }} />
                </div>
                <div className="chart-card">
                    <h3>视频保鲜期(在榜天数分布)</h3>
                    <ReactECharts option={longevityOption} style={{ height: 360 }} />
                </div>
            </div>

            <div className="chart-grid">
                <div className="chart-card">
                    <h3>创作者帕累托(头部 N 名创作者累计贡献视频%)</h3>
                    <ReactECharts option={paretoOption} style={{ height: 360 }} />
                </div>
                <div className="chart-card">
                    <h3>各分类 · 漏斗效率对比</h3>
                    <ReactECharts option={byCatOption} style={{ height: 360 }} />
                </div>
            </div>

            <div className="chart-card">
                <h3>头部 30 名创作者(帕累托原始数据)</h3>
                <table className="data-table">
                    <thead>
                        <tr>
                            <th>Rank</th>
                            <th>创作者</th>
                            <th style={{ textAlign: 'right' }}>在榜天数</th>
                            <th style={{ textAlign: 'right' }}>活跃跨度(天)</th>
                            <th style={{ textAlign: 'right' }}>创作者累计 %</th>
                            <th style={{ textAlign: 'right' }}>视频累计 %</th>
                        </tr>
                    </thead>
                    <tbody>
                        {pareto.data.map(d => (
                            <tr key={d.rank}>
                                <td><span className="badge badge-info">#{d.rank}</span></td>
                                <td style={{ maxWidth: 320, overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }} title={d.channel}>{d.channel}</td>
                                <td style={{ textAlign: 'right' }}>{d.trending_days}</td>
                                <td style={{ textAlign: 'right' }}>{d.lifespan_days}</td>
                                <td style={{ textAlign: 'right' }}>{d.cum_creator_pct.toFixed(2)}%</td>
                                <td style={{ textAlign: 'right', color: 'var(--primary)' }}>{d.cum_video_pct.toFixed(2)}%</td>
                            </tr>
                        ))}
                    </tbody>
                </table>
            </div>
        </div>
    );
}
