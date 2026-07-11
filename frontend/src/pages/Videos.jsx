import { useEffect, useState } from 'react';
import KpiCard from '../components/KpiCard';
import {
    fetchVideosPaginated,
    fetchCountryOptions,
    fetchCategoryOptions,
} from '../api';

const PAGE_SIZE = 20;

export default function Videos() {
    const [country, setCountry] = useState('GLOBAL');
    const [category, setCategory] = useState('');
    const [keyword, setKeyword] = useState('');
    const [countries, setCountries] = useState(['GLOBAL']);
    const [categories, setCategories] = useState([]);
    const [data, setData] = useState({ data: [], total: 0, page: 1, page_size: PAGE_SIZE, total_pages: 0 });
    const [page, setPage] = useState(1);
    const [loading, setLoading] = useState(true);
    const [err, setErr] = useState('');

    useEffect(() => {
        fetchCountryOptions().then(d => setCountries(['GLOBAL', ...d.data.filter(c => c !== 'GLOBAL')]));
        fetchCategoryOptions().then(d => setCategories(d.data || []));
    }, []);

    useEffect(() => { setPage(1); }, [country, category, keyword]);

    useEffect(() => {
        setLoading(true); setErr('');
        fetchVideosPaginated({
            country, category, keyword, page, page_size: PAGE_SIZE,
        }).then(d => setData(d))
          .catch(e => setErr(e.message))
          .finally(() => setLoading(false));
    }, [country, category, keyword, page]);

    const fmtInt = n => (n || 0).toLocaleString();
    const fmtPct = n => `${(n * 100 || 0).toFixed(2)}%`;

    return (
        <div>
            <div className="page-header">
                <h1>视频明细</h1>
                <p>每 (country, video_id) 取 trending_date 最新的行 · 标题模糊搜索 · 服务端分页</p>
            </div>

            <div className="filter-bar">
                <select value={country} onChange={e => setCountry(e.target.value)}>
                    {countries.map(c => <option key={c} value={c}>{c === 'GLOBAL' ? '🌍 全部国家' : c}</option>)}
                </select>
                <select value={category} onChange={e => setCategory(e.target.value)}>
                    <option value="">所有分类</option>
                    {categories.map(c => <option key={c} value={c}>{c}</option>)}
                </select>
                <input
                    type="text" placeholder="搜索标题关键词(例:trump)"
                    value={keyword} onChange={e => setKeyword(e.target.value)}
                />
            </div>

            <div className="kpi-grid">
                <KpiCard label="总命中" value={data.total.toLocaleString()} sub="unique videos" color="#4f46e5" />
                <KpiCard label="当前页" value={`${data.page} / ${data.total_pages || 1}`} sub="pagination" color="#3b82f6" />
                <KpiCard label="每页" value={PAGE_SIZE} sub="page_size" color="#10b981" />
            </div>

            {err && <div className="error-msg">{err}</div>}

            <div className="chart-card">
                {loading
                    ? <div className="loading">加载中...</div>
                    : (
                        <>
                            <table className="data-table">
                                <thead>
                                    <tr>
                                        <th>国家</th>
                                        <th>上榜日期</th>
                                        <th>分类</th>
                                        <th>标题</th>
                                        <th>频道</th>
                                        <th style={{ textAlign: 'right' }}>播放</th>
                                        <th style={{ textAlign: 'right' }}>点赞率</th>
                                        <th style={{ textAlign: 'right' }}>评论数</th>
                                        <th style={{ textAlign: 'right' }}>首发→上榜</th>
                                    </tr>
                                </thead>
                                <tbody>
                                    {data.data.map(v => (
                                        <tr key={`${v.country}-${v.video_id}`}>
                                            <td><span className="badge badge-muted">{v.country}</span></td>
                                            <td style={{ fontSize: 11, color: 'var(--text-muted)' }}>{v.trending_date}</td>
                                            <td><span className="badge badge-info">{v.category_name}</span></td>
                                            <td title={v.title} style={{ maxWidth: 360, overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>{v.title}</td>
                                            <td style={{ maxWidth: 180, overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }} title={v.channel_title}>{v.channel_title}</td>
                                            <td style={{ textAlign: 'right' }}>{fmtInt(v.views)}</td>
                                            <td style={{ textAlign: 'right' }}>{fmtPct(v.like_ratio)}</td>
                                            <td style={{ textAlign: 'right' }}>{fmtInt(v.comment_count)}</td>
                                            <td style={{ textAlign: 'right' }}>{v.days_to_trend} 天</td>
                                        </tr>
                                    ))}
                                </tbody>
                            </table>
                            <div className="pagination">
                                <button onClick={() => setPage(1)} disabled={page === 1}>« 首页</button>
                                <button onClick={() => setPage(p => Math.max(1, p - 1))} disabled={page === 1}>‹ 上一页</button>
                                <span>第 {data.page} / {data.total_pages || 1} 页,共 {data.total.toLocaleString()} 条</span>
                                <button onClick={() => setPage(p => Math.min(data.total_pages, p + 1))} disabled={page >= data.total_pages}>下一页 ›</button>
                                <button onClick={() => setPage(data.total_pages)} disabled={page >= data.total_pages}>末页 »</button>
                            </div>
                        </>
                    )}
            </div>
        </div>
    );
}
