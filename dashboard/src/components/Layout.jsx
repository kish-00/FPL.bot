import React, { useState } from 'react';
import { Link, useLocation, Outlet, useNavigate } from 'react-router-dom';
import { Home, User, Search, BarChart2, ArrowRight, Bot, Menu, X } from 'lucide-react';

const navItems = [
  { path: '/', label: 'Home', icon: Home },
  { path: '/agent', label: 'Agent', icon: Bot },
  { path: '/squad', label: 'Squad Optimizer', icon: User },
  { path: '/players', label: 'Players', icon: Search },
  { path: '/gameweeks', label: 'Gameweeks', icon: BarChart2 },
  { path: '/transfers', label: 'Transfers', icon: ArrowRight },
];

export function Navbar() {
  const location = useLocation();
  const navigate = useNavigate();
  const [menuOpen, setMenuOpen] = useState(false);

  return (
    <nav className="bg-white border-b border-border sticky top-0 z-50">
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
        <div className="flex items-center justify-between h-16">
          <div className="flex items-center gap-2">
            <div className="w-8 h-8 bg-accent rounded-lg flex items-center justify-center text-white font-bold text-sm">
              F
            </div>
            <span className="font-bold text-xl tracking-tight text-ink">FPL.bot</span>
          </div>
          <div className="hidden md:flex items-center gap-6">
            {navItems.map((item) => {
              const isActive = location.pathname === item.path;
              const Icon = item.icon;
              return (
                <Link
                  key={item.path}
                  to={item.path}
                  className={`flex items-center gap-2 px-3 py-2 rounded-lg text-sm font-medium transition-colors ${
                    isActive
                      ? 'bg-blue-50 text-accent'
                      : 'text-muted hover:bg-slate-light hover:text-accent'
                  }`}
                >
                  <Icon size={18} />
                  {item.label}
                </Link>
              );
            })}
          </div>
          <div className="flex items-center gap-3">
            <button
              className="md:hidden p-2 rounded-lg text-muted hover:bg-slate-light"
              onClick={() => setMenuOpen(!menuOpen)}
              aria-label="Open menu"
            >
              {menuOpen ? <X size={20} /> : <Menu size={20} />}
            </button>
            <Link
              to="/squad"
              className="hidden sm:inline-flex btn-primary text-sm"
            >
              Optimize Squad
            </Link>
          </div>
        </div>

        {/* Mobile menu */}
        <div className={`md:hidden transition-all duration-200 ease-in-out overflow-hidden ${
          menuOpen ? 'max-h-screen overflow-y-auto opacity-100 mt-2 pb-4' : 'max-h-0 opacity-0 mt-0 pb-0'
        }`}>
          <div className="space-y-1 border-t border-border pt-4">
            {navItems.map((item) => {
              const isActive = location.pathname === item.path;
              const Icon = item.icon;
              return (
                <Link
                  key={item.path}
                  to={item.path}
                  onClick={() => setMenuOpen(false)}
                  className={`flex items-center gap-3 px-4 py-3 rounded-lg text-sm font-medium transition-colors ${
                    isActive
                      ? 'bg-blue-50 text-accent'
                      : 'text-muted hover:bg-slate-light hover:text-accent'
                  }`}
                >
                  <Icon size={18} />
                  {item.label}
                </Link>
              );
            })}
            <div className="px-4 pt-4">
              <Link
                to="/squad"
                className="w-full btn-primary text-sm"
              >
                Optimize Squad
              </Link>
            </div>
          </div>
        </div>
      </div>
    </nav>
  );
}

export function Layout({ children }) {
  return (
    <div className="min-h-screen" style={{ background: 'var(--ds-background)' }}>
      <Navbar />
      <main className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-8">
        {children}
      </main>
    </div>
  );
}

export default Layout;
