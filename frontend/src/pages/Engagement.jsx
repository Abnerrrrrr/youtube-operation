import { useEffect, useState } from 'react';
import ReactECharts from 'echarts-for-react';
import KpiCard from '../components/KpiCard';
import {
    fetchEngagementDist,
    fetchEngagementScatter,
    fetchCountryComparison,
    fetchCountryOptions,
} from '../api';

const COLORS = ['#ef4444', '#f59e0b', '#10b981', '#3b82f6', '#8b5cf6', '#94a3b8'];

export default function Engagement() {
    const [country, setCountry] = useState('US');
    const [countries, setCountries] = useState(['GLOBAL']);
    const [dist, setDist] = useState([]);
    const [scatter, setScatter] = useState([]);
    const [comparison, setComparison] = useState([]);
    const [loading, setLoading] = useState(true);
    const [err, setErr] = useState('');

    useEffect(() => {
        fetchCountryOptions().then(d => setCountries(['GLOBAL', ...d.data.filter(c => c !== 'GLOBAL')]));
        fetchCountryComparison().then(d => setComparison(d.data || []));
    }, []);

    useEffect(() => {
        setLoading(true); setErr('');
        Promise.all([
            fetchEngagementDist(country),
            fetchEngagementScatter(country, 500),
        ]).then(([d, s]) => {
            setDist(d.data || []);
            setScatter(s.data || []);
        }).catch(e => setErr(e.message))
          .finally(() => setLoading(false));
    }, [country]);

    if (loading) return <div className="loading">加载中...</div>;
    if (err) return <div className="error-msg">{err}</div>;

    const fmtPct = n => `${(n * 100 || 0).toFixed(2)}%`;

    // 互动率分布柱图
    const distOption = {
        tooltip: { trigger: 'axis', axisPointer: { type: 'shadow' } },
        grid: { left: 50, right: 30, top: 30, bottom: 30 },
        xAxis: { type: 'category', data: dist.map(d => d.like_bucket) },
        yAxis: { type: 'value' },
        series: [{
            type: 'bar',
            data: dist.map((d, i) => ({ value: d.video_count, itemStyle: { color: COLORS[i % COLORS.length], borderRadius: [4, 4, 0, 0] } })),
            label: { show: true, position: 'top', fontSize: 11 },
        }],
    };

    // 散点:views vs like_ratio,气泡大小=评论数
    const scatterOption = {
        tooltip: {
            trigger: 'item',
            formatter: p => `<b>${p.data[3]}</b><br>${p.data[4]}<br>`
                + `views: ${(p.data[0] / 1e6).toFixed(1)}M<br>`
                + `like_ratio: ${fmtPct(p.data[1])}<br>`
                + `comment_count: ${p.data[2]}`,
        },
        grid: { left: 60, right: 30, top: 30, bottom: 50 },
        xAxis: { type: 'log', name: 'views (log)', nameLocation: 'middle', nameGap: 30 },
        yAxis: { type: 'value', name: 'like_ratio', nameLocation: 'middle', nameGap: 40,
                 axisLabel: { formatter: v => `${(v * 100).toFixed(1)}%` } },
        series: [{
            type: 'scatter', symbolSize: d => Math.min(Math.sqrt(d[2] / 50), 30),
            data: scatter.map(v => [v.views, v.like_ratio, v.comment_count, v.title, v.channel_title]),
            itemStyle: { color: '#4f46e5', opacity: 0.6 },
        }],
    };

    // 10 国对比
    const compOption = {
        tooltip: { trigger: 'axis' },
        legend: { data: ['中位点赞率', '中位评论率'], top: 0 },
        grid: { left: 50, right: 30, top: 40, bottom: 30 },
        xAxis: { type: 'category', data: comparison.map(c => c.country) },
        yAxis: { type: 'value', axisLabel: { formatter: v => `${(v * 100).toFixed(1)}%` } },
        series: [
            { name: '中位点赞率', type: 'bar', data: comparison.map(c => c.median_like_ratio),
              itemStyle: { color: '#4f46e5', borderRadius: [4, 4, 0, 0] } },
            { name: '中位评论率', type: 'bar', data: comparison.map(c => c.median_comment_ratio),
              itemStyle: { color: '#f59e0b', borderRadius: [4, 4, 0, 0] } },
        ],
    };

    const totalVideos = dist.reduce((s, d) => s + (d.video_count || 0), 0);

    return (
        <div>
            <div className="page-header" style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-end' }}>
                <div>
                    <h1>互动率分析</h1>
                    <p>like_ratio = likes / views · comment_ratio = comment_count / views</p>
                </div>
                <div className="filter-bar" style={{ margin: 0 }}>
                    <select value={country} onChange={e => setCountry(e.target.value)}>
                        {countries.map(c => <option key={c} value={c}>{c === 'GLOBAL' ? '🌍 全部国家' : c}</option>)}
                    </select>
                </div>
            </div>

            <div className="kpi-grid">
                <KpiCard label="样本数" value={totalVideos.toLocaleString()} sub="bucket 总和" color="#4f46e5" />
                <KpiCard label="3-5% 桶占比" value={fmtPct((dist.find(d => d.like_bucket === '3-5%')?.video_count || 0) / totalVideos)} color="#10b981" />
                <KpiCard label="1-3% 桶占比" value={fmtPct((dist.find(d => d.like_bucket === '1-3%')?.video_count || 0) / totalVideos)} color="#f59e0b" />
                <KpiCard label="高互动桶(5%+)" value={fmtPct(((dist.find(d => d.like_bucket === '5-10%')?.video_count || 0) + (dist.find(d => d.like_bucket === '10%+')?.video_count || 0)) / totalVideos)} color="#8b5cf6" />
            </div>

            <div className="chart-grid">
                <div className="chart-card">
                    <h3>点赞率分布桶</h3>
                    <ReactECharts option={distOption} style={{ height: 360 }} />
                </div>
                <div className="chart-card">
                    <h3>10 国互动率对比</h3>
                    <ReactECharts option={compOption} style={{ height: 360 }} />
                </div>
            </div>

            <div className="chart-card">
                <h3>Views × Like Ratio 散点(气泡=评论数,采样 {scatter.length} 个高播放视频)</h3>
                <ReactECharts option={scatterOption} style={{ height: 420 }} />
            </div>
        </div>
    );
}
