import { NavLink } from 'react-router-dom';

const navItems = [
    { to: '/',            label: '总览',     icon: '📊' },
    { to: '/funnel',      label: '漏斗留存', icon: '🔻' },
    { to: '/trending',    label: '热门趋势', icon: '🔥' },
    { to: '/engagement',  label: '互动率',   icon: '💬' },
    { to: '/time',        label: '时间规律', icon: '⏰' },
    { to: '/channels',    label: '频道分析', icon: '📺' },
    { to: '/rootcause',   label: '归因诊断', icon: '🩺' },
    { to: '/videos',      label: '视频明细', icon: '📋' },
];

export default function Layout({ children }) {
    return (
        <div className="app-layout">
            <aside className="sidebar">
                <div className="sidebar-logo">
                    YouTube <span>Trending</span>
                </div>
                <nav className="sidebar-nav">
                    {navItems.map(item => (
                        <NavLink
                            key={item.to}
                            to={item.to}
                            end={item.to === '/'}
                            className={({ isActive }) => isActive ? 'active' : ''}
                        >
                            <span className="nav-icon">{item.icon}</span>
                            {item.label}
                        </NavLink>
                    ))}
                </nav>
            </aside>
            <main className="main-content">
                {children}
            </main>
        </div>
    );
}
