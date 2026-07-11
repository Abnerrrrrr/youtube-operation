import { useEffect, useState } from 'react';
import ReactECharts from 'echarts-for-react';
import KpiCard from '../components/KpiCard';
import {
    fetchKpiOverview,
    fetchCategoriesShare,
    fetchTopChannels,
    fetchDateRange,
    fetchCountryOptions,
} from '../api';

const COLORS = ['#4f46e5', '#10b981', '#f59e0b', '#ef4444', '#3b82f6', '#8b5cf6', '#94a3b8', '#ec4899', '#14b8a6', '#f97316'];

export default function Overview() {
    const [country, setCountry] = useState('GLOBAL');
    const [countries, setCountries] = useState(['GLOBAL']);
    const [dateRange, setDateRange] = useState({ mn: '', mx: '' });
    const [kpi, setKpi] = useState(null);
    const [share, setShare] = useState([]);
    const [channels, setChannels] = useState([]);
    const [loading, setLoading] = useState(true);
    const [err, setErr] = useState('');

    useEffect(() => {
        fetchCountryOptions().then(d => setCountries(['GLOBAL', ...d.data.filter(c => c !== 'GLOBAL')]));
        fetchDateRange().then(d => setDateRange(d));
    }, []);

    useEffect(() => {
        setLoading(true);
        setErr('');
        Promise.all([
            fetchKpiOverview(country),
            fetchCategoriesShare(country, 8),
            fetchTopChannels(country, 10),
        ]).then(([k, s, c]) => {
            setKpi(k);
            setShare(s.data || []);
            setChannels((c.data || []).slice(0, 10));
        }).catch(e => setErr(e.message))
          .finally(() => setLoading(false));
    }, [country]);

    if (loading) return <div className="loading">加载中...</div>;
    if (err) return <div className="error-msg">{err}</div>;

    const fmtInt = n => (n || 0).toLocaleString();
    const fmtPct = n => `${(n * 100 || 0).toFixed(2)}%`;

    const pieOption = {
        tooltip: { trigger: 'item', formatter: '{b}: {c} ({d}%)' },
        legend: { type: 'scroll', bottom: 0, textStyle: { fontSize: 12 } },
        series: [{
            type: 'pie', radius: ['45%', '70%'], avoidLabelOverlap: true,
            label: { show: false }, labelLine: { show: false },
            data: share.map((s, i) => ({ name: s.category_name, value: s.video_count, itemStyle: { color: COLORS[i % COLORS.length] } })),
        }],
    };

    const barOption = {
        tooltip: { trigger: 'axis', axisPointer: { type: 'shadow' } },
        grid: { left: 100, right: 30, top: 20, bottom: 30 },
        xAxis: { type: 'value', axisLabel: { formatter: v => `${(v / 1e6).toFixed(0)}M` } },
        yAxis: { type: 'category', data: channels.map(c => c.channel_title).reverse() },
        series: [{
            type: 'bar', data: channels.map(c => c.total_views).reverse(),
            itemStyle: { color: '#4f46e5', borderRadius: [0, 4, 4, 0] },
        }],
    };

    return (
        <div>
            <div className="page-header" style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-end' }}>
                <div>
                    <h1>YouTube Trending 总览</h1>
                    <p>数据时间: {dateRange.mn} ~ {dateRange.mx} · 覆盖 10 个国家</p>
                </div>
                <div className="filter-bar" style={{ margin: 0 }}>
                    <select value={country} onChange={e => setCountry(e.target.value)}>
                        {countries.map(c => <option key={c} value={c}>{c === 'GLOBAL' ? '🌍 全部国家' : c}</option>)}
                    </select>
                </div>
            </div>

            <div className="kpi-grid">
                <KpiCard label="Trending 视频(去重)" value={fmtInt(kpi.total_videos)} sub="unique video_id" color="#4f46e5" />
                <KpiCard label="上榜次数(总行数)" value={fmtInt(kpi.total_trending_rows)} sub="trending rows" color="#3b82f6" />
                <KpiCard label="创作者数" value={fmtInt(kpi.total_channels)} sub="distinct channels" color="#10b981" />
                <KpiCard label="累计播放量" value={fmtInt(kpi.total_views)} sub="views" color="#f59e0b" />
                <KpiCard label="中位点赞率" value={fmtPct(kpi.median_like_ratio)} sub="likes / views" color="#ef4444" />
                <KpiCard label="中位评论率" value={fmtPct(kpi.median_comment_ratio)} sub="comments / views" color="#8b5cf6" />
            </div>

            <div className="chart-grid">
                <div className="chart-card">
                    <h3>分类占比(Top 8 + Other)</h3>
                    <ReactECharts option={pieOption} style={{ height: 360 }} />
                </div>
                <div className="chart-card">
                    <h3>Top 10 频道(按总播放量)</h3>
                    <ReactECharts option={barOption} style={{ height: 360 }} />
                </div>
            </div>
        </div>
    );
}
