import React from 'react';
import { Link, useLocation, Outlet } from 'react-router-dom';
import { Home, User, Search, TrendingUp, BarChart2, ArrowRight } from 'lucide-react';

const navItems = [
  { path: '/', label: 'Home', icon: Home },
  { path: '/squad', label: 'Squad Optimizer', icon: User },
  { path: '/players', label: 'Players', icon: Search },
  { path: '/gameweeks', label: 'Gameweeks', icon: BarChart2 },
  { path: '/ml', label: 'ML Predictions', icon: TrendingUp },
  { path: '/transfers', label: 'Transfers', icon: FiArrowRight },
  { path: '/draft', label: 'Draft Optimizer', icon: FiUser },
];

export function Navbar() {
  const location = useLocation();

  return (
    <nav className="bg-white border-b border-slate-200 sticky top-0 z-50">
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
        <div className="flex items-center justify-between h-16">
          <div className="flex items-center gap-2">
            <div className="w-8 h-8 bg-blue-600 rounded-lg flex items-center justify-center text-white font-bold">
              F
            </div>
            <span className="font-bold text-xl tracking-tight text-slate-900">FPL.bot</span>
          </div>
          <div className="hidden md:flex items-center gap-6">
            {navItems.map((item) => {
              const isActive = location.pathname === item.path;
              const Icon = item.icon;
              return (
                <Link
                  key={item.path}
                  to={item.path}
                  className={`flex items-center gap-2 px-3 py-2 rounded-md text-sm font-medium transition-colors ${
                    isActive
                      ? 'bg-blue-50 text-blue-600'
                      : 'text-slate-600 hover:bg-slate-100 hover:text-blue-600'
                  }`}
                >
                  <Icon size={18} />
                  {item.label}
                </Link>
              );
            })}
          </div>
          <div className="flex items-center gap-3">
            <Link
              to="/squad"
              className="btn-primary text-sm px-4 py-2"
            >
              Optimize Squad
            </Link>
          </div>
        </div>
      </div>
    </nav>
  );
}

export function Layout({ children }) {
  return (
    <div className="min-h-screen">
      <Navbar />
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-8">
        {children}
      </div>
    </div>
  );
}

export default Layout;
