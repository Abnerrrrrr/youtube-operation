import { useEffect, useState } from 'react';
import ReactECharts from 'echarts-for-react';
import KpiCard from '../components/KpiCard';
import {
    fetchCategoriesSummary,
    fetchTopVideos,
    fetchTopTags,
    fetchCountryOptions,
} from '../api';

const COLORS = ['#4f46e5', '#10b981', '#f59e0b', '#ef4444', '#3b82f6', '#8b5cf6', '#94a3b8', '#ec4899', '#14b8a6', '#f97316'];

export default function Trending() {
    const [country, setCountry] = useState('GLOBAL');
    const [countries, setCountries] = useState(['GLOBAL']);
    const [category, setCategory] = useState('');
    const [categories, setCategories] = useState([]);
    const [catSummary, setCatSummary] = useState([]);
    const [topVideos, setTopVideos] = useState([]);
    const [tags, setTags] = useState([]);
    const [loading, setLoading] = useState(true);
    const [err, setErr] = useState('');

    useEffect(() => {
        fetchCountryOptions().then(d => setCountries(['GLOBAL', ...d.data.filter(c => c !== 'GLOBAL')]));
    }, []);

    useEffect(() => {
        setLoading(true); setErr('');
        Promise.all([
            fetchCategoriesSummary(country, 50),
            fetchTopVideos(country, category || null, 10),
            fetchTopTags(country, 20),
        ]).then(([c, t, tg]) => {
            setCatSummary(c.data || []);
            setCategories((c.data || []).map(x => x.category_name));
            setTopVideos(t.data || []);
            setTags(tg.data || []);
        }).catch(e => setErr(e.message))
          .finally(() => setLoading(false));
    }, [country, category]);

    if (loading) return <div className="loading">加载中...</div>;
    if (err) return <div className="error-msg">{err}</div>;

    const fmtInt = n => (n || 0).toLocaleString();
    const fmtPct = n => `${(n * 100 || 0).toFixed(2)}%`;

    // 横向 bar:Top 15 分类按视频数
    const top15 = [...catSummary].sort((a, b) => a.video_count - b.video_count).slice(-15);
    const catBarOption = {
        tooltip: { trigger: 'axis', axisPointer: { type: 'shadow' } },
        grid: { left: 140, right: 40, top: 20, bottom: 30 },
        xAxis: { type: 'value' },
        yAxis: { type: 'category', data: top15.map(c => c.category_name) },
        series: [{
            type: 'bar',
            data: top15.map((c, i) => ({ value: c.video_count, itemStyle: { color: COLORS[i % COLORS.length], borderRadius: [0, 4, 4, 0] } })),
        }],
    };

    const tagBarOption = {
        tooltip: { trigger: 'axis', axisPointer: { type: 'shadow' } },
        grid: { left: 140, right: 40, top: 20, bottom: 30 },
        xAxis: { type: 'value' },
        yAxis: { type: 'category', data: tags.map(t => t.tag).reverse() },
        series: [{
            type: 'bar',
            data: tags.map(t => t.video_count).reverse(),
            itemStyle: { color: '#3b82f6', borderRadius: [0, 4, 4, 0] },
        }],
    };

    const topKpi = catSummary[0] || {};
    const topAvg = topVideos.length
        ? topVideos.reduce((s, v) => s + (v.views || 0), 0) / topVideos.length
        : 0;

    return (
        <div>
            <div className="page-header" style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-end' }}>
                <div>
                    <h1>热门分类与视频</h1>
                    <p>用 SQL ROW_NUMBER() 窗口函数预计算每分类 Top {topVideos.length || 10} 视频</p>
                </div>
                <div className="filter-bar" style={{ margin: 0 }}>
                    <select value={country} onChange={e => { setCountry(e.target.value); setCategory(''); }}>
                        {countries.map(c => <option key={c} value={c}>{c === 'GLOBAL' ? '🌍 全部国家' : c}</option>)}
                    </select>
                    <select value={category} onChange={e => setCategory(e.target.value)}>
                        <option value="">所有分类</option>
                        {categories.map(c => <option key={c} value={c}>{c}</option>)}
                    </select>
                </div>
            </div>

            <div className="kpi-grid">
                <KpiCard label="分类总数" value={catSummary.length} color="#4f46e5" />
                <KpiCard label="最热门分类" value={topKpi.category_name || '-'} sub={`${fmtInt(topKpi.video_count)} 个视频`} color="#10b981" />
                <KpiCard label="Top 10 平均播放" value={fmtInt(topAvg)} color="#f59e0b" />
            </div>

            <div className="chart-grid">
                <div className="chart-card">
                    <h3>Top 15 分类(按视频数)</h3>
                    <ReactECharts option={catBarOption} style={{ height: 420 }} />
                </div>
                <div className="chart-card">
                    <h3>Top 20 高频 tag</h3>
                    <ReactECharts option={tagBarOption} style={{ height: 420 }} />
                </div>
            </div>

            <div className="chart-card">
                <h3>{category ? `${country} / ${category} / Top ${topVideos.length}` : `${country} / 所有分类 / Top ${topVideos.length}`}</h3>
                <table className="data-table">
                    <thead>
                        <tr>
                            <th>Rank</th><th>标题</th><th>频道</th>
                            <th style={{ textAlign: 'right' }}>播放量</th>
                            <th style={{ textAlign: 'right' }}>点赞率</th>
                            <th style={{ textAlign: 'right' }}>评论率</th>
                            <th style={{ textAlign: 'right' }}>首发→上榜</th>
                        </tr>
                    </thead>
                    <tbody>
                        {topVideos.map(v => (
                            <tr key={`${v.country}-${v.video_id}-${v.rank_in_category}`}>
                                <td><span className="badge badge-info">#{v.rank_in_category}</span></td>
                                <td title={v.title} style={{ maxWidth: 360, overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>{v.title}</td>
                                <td>{v.channel_title}</td>
                                <td style={{ textAlign: 'right' }}>{fmtInt(v.views)}</td>
                                <td style={{ textAlign: 'right' }}>{fmtPct(v.like_ratio)}</td>
                                <td style={{ textAlign: 'right' }}>{fmtPct(v.comment_ratio)}</td>
                                <td style={{ textAlign: 'right' }}>{v.days_to_trend} 天</td>
                            </tr>
                        ))}
                    </tbody>
                </table>
            </div>
        </div>
    );
}
