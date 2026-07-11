import { useEffect, useState } from 'react';
import ReactECharts from 'echarts-for-react';
import KpiCard from '../components/KpiCard';
import {
    fetchTimeHeatmap,
    fetchWeekdayDist,
    fetchWeekendVsWeekday,
    fetchCountryOptions,
} from '../api';

const WEEKDAY_LABELS = ['周一', '周二', '周三', '周四', '周五', '周六', '周日'];

export default function TimePatterns() {
    const [country, setCountry] = useState('GLOBAL');
    const [countries, setCountries] = useState(['GLOBAL']);
    const [heatmap, setHeatmap] = useState([]);
    const [weekday, setWeekday] = useState([]);
    const [wkn, setWkn] = useState([]);
    const [loading, setLoading] = useState(true);
    const [err, setErr] = useState('');

    useEffect(() => {
        fetchCountryOptions().then(d => setCountries(['GLOBAL', ...d.data.filter(c => c !== 'GLOBAL')]));
    }, []);

    useEffect(() => {
        setLoading(true); setErr('');
        Promise.all([
            fetchTimeHeatmap(country),
            fetchWeekdayDist(country),
            fetchWeekendVsWeekday(country),
        ]).then(([h, w, k]) => {
            setHeatmap(h.data || []);
            setWeekday(w.data || []);
            setWkn(k.data || []);
        }).catch(e => setErr(e.message))
          .finally(() => setLoading(false));
    }, [country]);

    if (loading) return <div className="loading">加载中...</div>;
    if (err) return <div className="error-msg">{err}</div>;

    // Heatmap
    const heatData = heatmap.map(d => [d.publish_hour, d.publish_weekday, d.video_count]);
    const maxV = Math.max(...heatmap.map(d => d.video_count || 0));
    const heatOption = {
        tooltip: { position: 'top',
            formatter: p => `${WEEKDAY_LABELS[p.data[1]]} ${p.data[0]}:00<br>视频数: ${p.data[2]}` },
        grid: { left: 60, right: 30, top: 30, bottom: 50 },
        xAxis: { type: 'category', data: Array.from({ length: 24 }, (_, i) => i),
                 splitArea: { show: true },
                 axisLabel: { formatter: v => `${v}:00` } },
        yAxis: { type: 'category', data: WEEKDAY_LABELS, splitArea: { show: true } },
        visualMap: { min: 0, max: maxV, calculable: true, orient: 'horizontal',
                    left: 'center', bottom: 0, inRange: { color: ['#f1f5f9', '#4f46e5'] } },
        series: [{ type: 'heatmap', data: heatData, label: { show: false } }],
    };

    // 折线:周一到周日
    const lineOption = {
        tooltip: { trigger: 'axis' },
        legend: { data: ['视频数', '平均点赞率'], top: 0 },
        grid: { left: 50, right: 50, top: 40, bottom: 30 },
        xAxis: { type: 'category', data: weekday.map(d => WEEKDAY_LABELS[d.publish_weekday]) },
        yAxis: [
            { type: 'value', name: '视频数' },
            { type: 'value', name: '点赞率', axisLabel: { formatter: v => `${(v * 100).toFixed(1)}%` } },
        ],
        series: [
            { name: '视频数', type: 'line', data: weekday.map(d => d.total_videos),
              itemStyle: { color: '#4f46e5' }, smooth: true, areaStyle: { opacity: 0.15 } },
            { name: '平均点赞率', type: 'line', yAxisIndex: 1,
              data: weekday.map(d => d.avg_like_ratio),
              itemStyle: { color: '#f59e0b' }, smooth: true },
        ],
    };

    // 周末 vs 工作日 双轴
    const wknOption = {
        tooltip: { trigger: 'axis' },
        legend: { data: ['工作日', '周末'], top: 0 },
        grid: { left: 50, right: 50, top: 40, bottom: 30 },
        xAxis: { type: 'category', data: wkn.map(d => `${d.publish_hour}:00`) },
        yAxis: [
            { type: 'value', name: '视频数' },
            { type: 'value', name: '点赞率', axisLabel: { formatter: v => `${(v * 100).toFixed(1)}%` } },
        ],
        series: [
            { name: '工作日', type: 'bar', data: wkn.map(d => d.weekday_videos),
              itemStyle: { color: '#4f46e5' } },
            { name: '周末', type: 'bar', data: wkn.map(d => d.weekend_videos),
              itemStyle: { color: '#10b981' } },
        ],
    };

    const totalVideos = weekday.reduce((s, d) => s + (d.total_videos || 0), 0);
    const weekendShare = (() => {
        const wd = weekday.filter(d => d.publish_weekday < 5).reduce((s, d) => s + d.total_videos, 0);
        const we = weekday.filter(d => d.publish_weekday >= 5).reduce((s, d) => s + d.total_videos, 0);
        return totalVideos ? we / totalVideos : 0;
    })();

    return (
        <div>
            <div className="page-header" style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-end' }}>
                <div>
                    <h1>时间规律</h1>
                    <p>发布时间的星期×小时分布 — 找爆款"黄金窗口"</p>
                </div>
                <div className="filter-bar" style={{ margin: 0 }}>
                    <select value={country} onChange={e => setCountry(e.target.value)}>
                        {countries.map(c => <option key={c} value={c}>{c === 'GLOBAL' ? '🌍 全部国家' : c}</option>)}
                    </select>
                </div>
            </div>

            <div className="kpi-grid">
                <KpiCard label="总样本数" value={totalVideos.toLocaleString()} sub="trending rows" color="#4f46e5" />
                <KpiCard label="周末占比" value={`${(weekendShare * 100).toFixed(1)}%`} sub="Sat+Sun 占比" color="#10b981" />
                <KpiCard label="高峰小时" value={`${wkn.reduce((m, d) => d.weekday_videos > m.weekday_videos ? d : m, { weekday_videos: 0, publish_hour: 0 }).publish_hour}:00`} sub="工作日" color="#f59e0b" />
            </div>

            <div className="chart-card chart-card-full" style={{ marginBottom: 20 }}>
                <h3>发布热力图(7×24)</h3>
                <ReactECharts option={heatOption} style={{ height: 400 }} />
            </div>

            <div className="chart-grid">
                <div className="chart-card">
                    <h3>一周七天趋势</h3>
                    <ReactECharts option={lineOption} style={{ height: 360 }} />
                </div>
                <div className="chart-card">
                    <h3>工作日 vs 周末(按时段)</h3>
                    <ReactECharts option={wknOption} style={{ height: 360 }} />
                </div>
            </div>
        </div>
    );
}
