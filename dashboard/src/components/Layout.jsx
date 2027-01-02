import React, { useState } from 'react';
import { Link, useLocation, useNavigate } from 'react-router-dom';
import { Home, User, Search, Calendar, ArrowRight, Bot, Menu, X, Wand2 } from 'lucide-react';
import { useSavedEntryId } from '../lib/fpl';

/**
 * Navigation is organised around what an FPL manager does each gameweek:
 * look at their team → get moves → browse the market → check fixtures → read
 * the weekly plan. "Squad builder" (draft from scratch) is kept for new players.
 */
const navItems = [
  { key: 'team', label: 'My Team', icon: User, base: '/entry' },
  { key: 'transfers', label: 'Transfers', icon: ArrowRight, path: '/transfers', base: '/transfers' },
  { key: 'players', label: 'Players', icon: Search, path: '/players', base: '/players' },
  { key: 'gameweeks', label: 'Fixtures', icon: Calendar, path: '/gameweeks', base: '/gameweeks' },
  { key: 'squad', label: 'Squad Builder', icon: Wand2, path: '/squad', base: '/squad' },
  { key: 'agent', label: 'Plan', icon: Bot, path: '/agent', base: '/agent' },
];

export function Navbar() {
  const location = useLocation();
  const navigate = useNavigate();
  const savedEntryId = useSavedEntryId();
  const [menuOpen, setMenuOpen] = useState(false);

  const pathOf = (item) => (item.key === 'team' && savedEntryId ? `${item.base}/${savedEntryId}` : item.key === 'team' ? '/' : item.path);
  const isActive = (item) =>
    item.key === 'team' ? location.pathname.startsWith('/entry') : location.pathname.startsWith(item.base);

  const brand = (
    <Link to="/" className="flex items-center gap-2.5" aria-label="FPL.bot home">
      <span className="w-9 h-9 bg-accent rounded-lg flex items-center justify-center text-white font-bold text-sm font-display shadow-card">
        F
      </span>
      <span className="font-bold text-lg tracking-tight text-ink font-display">FPL.bot</span>
    </Link>
  );

  const links = (onClick) =>
    navItems.map((item) => {
      const Icon = item.icon;
      const active = isActive(item);
      return (
        <Link
          key={item.key}
          to={pathOf(item)}
          onClick={onClick}
          className={`nav-link ${active ? 'nav-link-active' : ''}`}
          aria-current={active ? 'page' : undefined}
        >
          <Icon size={16} aria-hidden="true" />
          {item.label}
        </Link>
      );
    });

  return (
    <nav className="bg-surface/90 backdrop-blur border-b border-border sticky top-0 z-50">
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
        <div className="flex items-center justify-between h-16 gap-4">
          {brand}
          <div className="hidden lg:flex items-center gap-1">{links()}</div>
          <div className="flex items-center gap-2">
            {savedEntryId ? (
              <button
                type="button"
                onClick={() => navigate(`/entry/${savedEntryId}`)}
                className="hidden sm:inline-flex items-center gap-1.5 rounded-full border border-border bg-background px-3 py-1.5 text-xs font-semibold text-ink hover:border-accent transition-colors"
                title="Your saved entry — open My Team"
              >
                <span className="w-1.5 h-1.5 rounded-full bg-glow" aria-hidden="true" />
                Entry #{savedEntryId}
              </button>
            ) : (
              <button
                type="button"
                onClick={() => navigate('/#lookup')}
                className="hidden sm:inline-flex btn btn-primary btn-sm"
              >
                <Home size={14} aria-hidden="true" /> Find my team
              </button>
            )}
            <button
              type="button"
              className="lg:hidden p-2 rounded-lg text-muted hover:bg-neutral-soft"
              onClick={() => setMenuOpen((open) => !open)}
              aria-expanded={menuOpen}
              aria-label={menuOpen ? 'Close menu' : 'Open menu'}
            >
              {menuOpen ? <X size={20} /> : <Menu size={20} />}
            </button>
          </div>
        </div>

        {/* Mobile / tablet menu */}
        <div
          className={`lg:hidden transition-all duration-200 ease-in-out overflow-hidden ${
            menuOpen ? 'max-h-screen opacity-100 mt-2 pb-4' : 'max-h-0 opacity-0 mt-0 pb-0'
          }`}
        >
          <div className="space-y-1 border-t border-border pt-3">
            {links(() => setMenuOpen(false))}
            <div className="px-3 pt-3">
              {savedEntryId ? (
                <button
                  type="button"
                  onClick={() => {
                    setMenuOpen(false);
                    navigate(`/entry/${savedEntryId}`);
                  }}
                  className="w-full btn btn-secondary btn-sm"
                >
                  Open entry #{savedEntryId}
                </button>
              ) : (
                <button
                  type="button"
                  onClick={() => {
                    setMenuOpen(false);
                    navigate('/#lookup');
                  }}
                  className="w-full btn btn-primary btn-sm"
                >
                  <Home size={14} aria-hidden="true" /> Find my team
                </button>
              )}
            </div>
          </div>
        </div>
      </div>
    </nav>
  );
}

export function Footer() {
  return (
    <footer className="border-t border-border mt-12">
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-8 flex flex-col md:flex-row md:items-start md:justify-between gap-6 text-sm text-muted">
        <div className="max-w-xl">
          <p className="flex items-center gap-2 font-semibold text-ink">
            <span className="w-6 h-6 bg-accent rounded-md flex items-center justify-center text-white text-xs font-bold">F</span>
            FPL.bot
          </p>
          <p className="mt-2">
            Recommendations only — always review before the FPL deadline. Built on the official
            Fantasy Premier League API; not affiliated with the Premier League.
          </p>
        </div>
        <nav className="flex flex-col gap-1.5" aria-label="Footer">
          <a href="/agent-network.json" className="hover:text-accent hover:underline">
            Agent network descriptor
          </a>
          <Link to="/agent" className="hover:text-accent hover:underline">
            How the weekly plan works
          </Link>
          <a href="https://fantasy.premierleague.com/" className="hover:text-accent hover:underline" rel="noreferrer" target="_blank">
            Official FPL site ↗
          </a>
        </nav>
      </div>
    </footer>
  );
}

export function Layout({ children }) {
  return (
    <div className="min-h-screen flex flex-col bg-background">
      <a
        href="#main"
        className="sr-only focus:not-sr-only focus:absolute focus:top-2 focus:left-2 focus:z-[60] focus:bg-accent focus:text-white focus:px-3 focus:py-2 focus:rounded-md"
      >
        Skip to content
      </a>
      <Navbar />
      <main id="main" className="max-w-7xl mx-auto w-full px-4 sm:px-6 lg:px-8 py-8 flex-1">
        {children}
      </main>
      <Footer />
    </div>
  );
}

export default Layout;
