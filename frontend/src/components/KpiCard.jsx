export default function KpiCard({ label, value, sub, color }) {
    return (
        <div className="kpi-card" style={color ? { borderLeft: `4px solid ${color}` } : {}}>
            <div className="kpi-label">{label}</div>
            <div className="kpi-value" style={color ? { color } : {}}>{value}</div>
            {sub && <div className="kpi-sub">{sub}</div>}
        </div>
    );
}
