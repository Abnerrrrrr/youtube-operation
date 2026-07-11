import { useEffect, useState } from 'react';
import ReactECharts from 'echarts-for-react';
import KpiCard from '../components/KpiCard';
import {
    fetchRootcauseSnapshot,
    fetchCreatorActivity,
    fetchControversialVideos,
    fetchSciTechTopVideos,
} from '../api';

const CHECK_META = [
    { key: 'check_external_env',    label: '外部环境(节假日/竞品)', tip: '检查当前周是否含重大节假日(Memorial Day 等)' },
    { key: 'check_creator_activity', label: '创作者活跃度',          tip: 'Top 10 频道发布数较对比周下降 > 20%' },
    { key: 'check_controversial',    label: '争议话题(高播放低互动)', tip: 'likes/views<0.5% 且 views>100k 的视频数上升' },
    { key: 'check_new_video_ratio',  label: '新视频占比',             tip: '首发到上榜 < 3 天的"新"视频比例下降' },
    { key: 'check_category_share',   label: '分类分布稳定性',         tip: 'Sci/Tech 占总 trending 比例变化 > 3pp' },
];

function Badge({ flag }) {
    if (flag === 'WARN') return <span className="badge badge-warn">⚠ WARN</span>;
    if (flag === 'OK')   return <span className="badge badge-success">✓ OK</span>;
    return <span className="badge badge-muted">— N/A</span>;
}

export default function RootCause() {
    const [snap, setSnap] = useState(null);
    const [creators, setCreators] = useState({ current_week: [], compare_week: [] });
    const [controversial, setControversial] = useState([]);
    const [topSciTech, setTopSciTech] = useState([]);
    const [loading, setLoading] = useState(true);
    const [err, setErr] = useState('');

    useEffect(() => {
        setLoading(true); setErr('');
        Promise.all([
            fetchRootcauseSnapshot(),
            fetchCreatorActivity(),
            fetchControversialVideos(),
            fetchSciTechTopVideos(),
        ]).then(([s, c, v, t]) => {
            setSnap(s);
            setCreators(c);
            setControversial(v.data || []);
            setTopSciTech(t.data || []);
        }).catch(e => setErr(e.message))
          .finally(() => setLoading(false));
    }, []);

    if (loading) return <div className="loading">加载中...</div>;
    if (err) return <div className="error-msg">{err}</div>;
    if (!snap) return <div className="loading">无 RootCause 数据(请先跑流水线)</div>;

    const fmtPct = n => `${(n * 100 || 0).toFixed(2)}%`;
    const deltaColor = snap.delta_pct >= 0 ? '#10b981' : '#ef4444';

    // 创作者对比柱图
    const creatorOption = {
        tooltip: { trigger: 'axis' },
        legend: { data: ['对比周', '当前周'], top: 0 },
        grid: { left: 120, right: 30, top: 40, bottom: 30 },
        xAxis: { type: 'value' },
        yAxis: { type: 'category',
                 data: Array.from(new Set([...creators.current_week.map(c => c.channel_title),
                                            ...creators.compare_week.map(c => c.channel_title)])).slice(0, 10) },
        series: [
            { name: '对比周', type: 'bar',
              data: creators.compare_week.map(c => c.videos),
              itemStyle: { color: '#94a3b8', borderRadius: [0, 4, 4, 0] } },
            { name: '当前周', type: 'bar',
              data: creators.current_week.map(c => c.videos),
              itemStyle: { color: '#4f46e5', borderRadius: [0, 4, 4, 0] } },
        ],
    };

    // 5 项归因检查树
    const checkTreeOption = {
        tooltip: { trigger: 'item', formatter: p => p.data.label },
        series: [{
            type: 'tree', data: [{
                name: 'Sci/Tech 周环比 Δ%', label: { color: deltaColor },
                children: CHECK_META.map(m => {
                    const flag = snap[m.key];
                    return {
                        name: `${m.label}: ${flag}`,
                        label: { color: flag === 'WARN' ? '#f59e0b' : flag === 'OK' ? '#10b981' : '#94a3b8' },
                        itemStyle: { color: flag === 'WARN' ? '#fef3c7' : flag === 'OK' ? '#d1fae5' : '#e2e8f0' },
                    };
                }),
            }],
            top: 20, left: '15%', bottom: 20, right: '15%',
            symbolSize: 12, orient: 'LR',
            initialTreeDepth: 2, label: { fontSize: 13 },
            leaves: { label: { align: 'left', verticalAlign: 'middle', position: 'right' } },
            expandAndCollapse: false, animationDuration: 0,
        }],
    };

    const triggered = CHECK_META.filter(m => snap[m.key] === 'WARN').length;
    const verdict = snap.delta_pct < 0
        ? `⚠️ 点赞率较对比周下降 ${Math.abs(snap.delta_pct).toFixed(2)}%,${triggered} 项归因检查触发,建议进一步排查。`
        : `✓ 点赞率较对比周上升 ${snap.delta_pct.toFixed(2)}%,${triggered} 项归因检查触发,整体健康。`;

    return (
        <div>
            <div className="page-header">
                <h1>归因诊断:Sci/Tech 周环比</h1>
                <p>当前周 {snap.current_week_start} ~ {snap.current_week_end} vs 对比周 {snap.compare_week_start} ~ {snap.compare_week_end}</p>
            </div>

            <div className="kpi-grid">
                <KpiCard label="当前周 like_ratio" value={fmtPct(snap.current_like_ratio)} color="#4f46e5" />
                <KpiCard label="对比周 like_ratio" value={fmtPct(snap.prev_like_ratio)} color="#94a3b8" />
                <KpiCard label="周环比 Δ%" value={`${snap.delta_pct >= 0 ? '+' : ''}${snap.delta_pct.toFixed(2)}%`} sub="已四舍五入" color={deltaColor} />
                <KpiCard label="触发检查" value={`${triggered} / 5`} sub="自动化归因项" color={triggered ? '#f59e0b' : '#10b981'} />
            </div>

            <div className="chart-grid">
                <div className="chart-card">
                    <h3>5 项归因检查</h3>
                    <ReactECharts option={checkTreeOption} style={{ height: 320 }} />
                    <div style={{ marginTop: 8, fontSize: 13, color: 'var(--text-muted)' }}>
                        {CHECK_META.map(m => (
                            <div key={m.key} style={{ display: 'flex', justifyContent: 'space-between', padding: '4px 0' }}>
                                <span>· {m.label}</span><Badge flag={snap[m.key]} />
                            </div>
                        ))}
                    </div>
                </div>
                <div className="chart-card">
                    <h3>Top 10 Sci/Tech 频道 · 两周对比</h3>
                    <ReactECharts option={creatorOption} style={{ height: 320 }} />
                </div>
            </div>

            <div className="error-msg" style={{ background: triggered ? '#fffbeb' : '#ecfdf5',
                                                  color: triggered ? '#92400e' : '#065f46',
                                                  border: triggered ? '1px solid #fcd34d' : '1px solid #6ee7b7' }}>
                <b>诊断结论:</b> {verdict}
            </div>

            <div className="chart-card" style={{ marginBottom: 20 }}>
                <h3>Sci/Tech 当前周 Top {topSciTech.length} 视频</h3>
                <table className="data-table">
                    <thead>
                        <tr>
                            <th>Rank</th><th>标题</th><th>频道</th>
                            <th style={{ textAlign: 'right' }}>播放</th>
                            <th style={{ textAlign: 'right' }}>点赞率</th>
                            <th style={{ textAlign: 'right' }}>评论率</th>
                        </tr>
                    </thead>
                    <tbody>
                        {topSciTech.map(v => (
                            <tr key={`${v.country}-${v.video_id}-${v.rank_in_category}`}>
                                <td><span className="badge badge-info">#{v.rank_in_category}</span></td>
                                <td title={v.title} style={{ maxWidth: 360, overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>{v.title}</td>
                                <td>{v.channel_title}</td>
                                <td style={{ textAlign: 'right' }}>{(v.views || 0).toLocaleString()}</td>
                                <td style={{ textAlign: 'right' }}>{fmtPct(v.like_ratio)}</td>
                                <td style={{ textAlign: 'right' }}>{fmtPct(v.comment_ratio)}</td>
                            </tr>
                        ))}
                    </tbody>
                </table>
            </div>

            <div className="chart-card">
                <h3>争议话题视频(likes/views &lt; 0.5% 且 views &gt; 100k,当前周共 {controversial.length} 个)</h3>
                {controversial.length === 0
                    ? <p style={{ color: 'var(--text-muted)', padding: 20 }}>无争议话题视频 ✓</p>
                    : (
                        <table className="data-table">
                            <thead>
                                <tr>
                                    <th>日期</th><th>标题</th><th>频道</th>
                                    <th style={{ textAlign: 'right' }}>播放</th>
                                    <th style={{ textAlign: 'right' }}>点赞率</th>
                                    <th style={{ textAlign: 'right' }}>评论数</th>
                                </tr>
                            </thead>
                            <tbody>
                                {controversial.map(v => (
                                    <tr key={v.video_id}>
                                        <td style={{ fontSize: 11, color: 'var(--text-muted)' }}>{v.trending_date}</td>
                                        <td title={v.title} style={{ maxWidth: 360, overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>{v.title}</td>
                                        <td>{v.channel_title}</td>
                                        <td style={{ textAlign: 'right', color: 'var(--danger)' }}>{(v.views || 0).toLocaleString()}</td>
                                        <td style={{ textAlign: 'right', color: 'var(--danger)' }}>{fmtPct(v.like_ratio)}</td>
                                        <td style={{ textAlign: 'right' }}>{(v.comment_count || 0).toLocaleString()}</td>
                                    </tr>
                                ))}
                            </tbody>
                        </table>
                    )}
            </div>
        </div>
    );
}
