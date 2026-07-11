import { useEffect, useState } from 'react';
import ReactECharts from 'echarts-for-react';
import KpiCard from '../components/KpiCard';
import {
    fetchTopChannels,
    fetchChannelScatter,
    fetchCountryOptions,
} from '../api';

export default function Channels() {
    const [country, setCountry] = useState('GLOBAL');
    const [countries, setCountries] = useState(['GLOBAL']);
    const [top, setTop] = useState([]);
    const [scatter, setScatter] = useState([]);
    const [loading, setLoading] = useState(true);
    const [err, setErr] = useState('');

    useEffect(() => {
        fetchCountryOptions().then(d => setCountries(['GLOBAL', ...d.data.filter(c => c !== 'GLOBAL')]));
    }, []);

    useEffect(() => {
        setLoading(true); setErr('');
        Promise.all([
            fetchTopChannels(country, 30),
            fetchChannelScatter(country, 300),
        ]).then(([t, s]) => {
            setTop(t.data || []);
            setScatter(s.data || []);
        }).catch(e => setErr(e.message))
          .finally(() => setLoading(false));
    }, [country]);

    if (loading) return <div className="loading">加载中...</div>;
    if (err) return <div className="error-msg">{err}</div>;

    const fmtInt = n => (n || 0).toLocaleString();
    const fmtPct = n => `${(n * 100 || 0).toFixed(2)}%`;

    // 散点:video_count vs total_views, 气泡=中位点赞率
    const scatterOption = {
        tooltip: {
            trigger: 'item',
            formatter: p => `<b>${p.data[2]}</b><br>视频数: ${p.data[0]}<br>`
                + `总播放: ${(p.data[1] / 1e6).toFixed(1)}M<br>`
                + `中位点赞率: ${fmtPct(p.data[3])}`,
        },
        grid: { left: 60, right: 30, top: 30, bottom: 50 },
        xAxis: { type: 'log', name: 'video_count (log)', nameLocation: 'middle', nameGap: 30 },
        yAxis: { type: 'log', name: 'total_views (log)', nameLocation: 'middle', nameGap: 42,
                 axisLabel: { formatter: v => `${(v / 1e6).toFixed(0)}M` } },
        series: [{
            type: 'scatter',
            symbolSize: d => Math.min(20 + Math.sqrt(d[3] * 10000), 40),
            data: scatter.map(c => [c.video_count, c.total_views, c.channel_title, c.median_like_ratio || 0]),
            itemStyle: { color: '#10b981', opacity: 0.65 },
        }],
    };

    const totalViews = top.reduce((s, c) => s + (c.total_views || 0), 0);
    const top1Share = top[0] ? top[0].total_views / totalViews : 0;
    const top5Share = top.slice(0, 5).reduce((s, c) => s + c.total_views, 0) / totalViews;

    return (
        <div>
            <div className="page-header" style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-end' }}>
                <div>
                    <h1>频道分析</h1>
                    <p>头部创作者集中度 + 视频数 vs 播放量分布</p>
                </div>
                <div className="filter-bar" style={{ margin: 0 }}>
                    <select value={country} onChange={e => setCountry(e.target.value)}>
                        {countries.map(c => <option key={c} value={c}>{c === 'GLOBAL' ? '🌍 全部国家' : c}</option>)}
                    </select>
                </div>
            </div>

            <div className="kpi-grid">
                <KpiCard label="Top 30 频道总播放" value={fmtInt(totalViews)} color="#4f46e5" />
                <KpiCard label="Top 1 占比" value={fmtPct(top1Share)} sub="头部集中度" color="#ef4444" />
                <KpiCard label="Top 5 占比" value={fmtPct(top5Share)} sub="前 5 名" color="#f59e0b" />
                <KpiCard label="采样本数" value={scatter.length} sub="scatter points" color="#10b981" />
            </div>

            <div className="chart-card chart-card-full" style={{ marginBottom: 20 }}>
                <h3>频道视频数 × 总播放量(气泡=中位点赞率)</h3>
                <ReactECharts option={scatterOption} style={{ height: 480 }} />
            </div>

            <div className="chart-card">
                <h3>Top 30 频道明细</h3>
                <table className="data-table">
                    <thead>
                        <tr>
                            <th>#</th><th>频道</th>
                            <th style={{ textAlign: 'right' }}>视频数</th>
                            <th style={{ textAlign: 'right' }}>总播放</th>
                            <th style={{ textAlign: 'right' }}>中位播放</th>
                            <th style={{ textAlign: 'right' }}>中位点赞率</th>
                            <th style={{ textAlign: 'right' }}>分类数</th>
                            <th>持续在榜</th>
                        </tr>
                    </thead>
                    <tbody>
                        {top.map((c, i) => (
                            <tr key={`${c.country}-${c.channel_title}`}>
                                <td><span className="badge badge-info">{i + 1}</span></td>
                                <td style={{ maxWidth: 280, overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }} title={c.channel_title}>{c.channel_title}</td>
                                <td style={{ textAlign: 'right' }}>{c.video_count}</td>
                                <td style={{ textAlign: 'right' }}>{fmtInt(c.total_views)}</td>
                                <td style={{ textAlign: 'right' }}>{fmtInt(c.median_views)}</td>
                                <td style={{ textAlign: 'right' }}>{fmtPct(c.median_like_ratio)}</td>
                                <td style={{ textAlign: 'right' }}>{c.total_categories}</td>
                                <td style={{ fontSize: 11, color: 'var(--text-muted)' }}>
                                    {c.first_trending_date} ~ {c.last_trending_date}
                                </td>
                            </tr>
                        ))}
                    </tbody>
                </table>
            </div>
        </div>
    );
}
