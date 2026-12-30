import React, { useState, useEffect } from 'react';
import { Card, Skeleton } from '../components/Card';
import { api } from '../lib/api';
import {
  Activity,
  Calendar,
  TrendingUp,
  TrendingDown,
  Clock,
  ShieldCheck,
  Bot,
  Users,
} from 'lucide-react';

export function HomePage() {
  const [totalPlayers, setTotalPlayers] = useState(null);
  const [upcomingGWs, setUpcomingGWs] = useState(null);
  const [priceChanges, setPriceChanges] = useState(null);
  const [systemHealth, setSystemHealth] = useState(null);
  const [players, setPlayers] = useState([]);
  const [gameweeks, setGameweeks] = useState([]);
  const [plan, setPlan] = useState(null);
  const [timeLeft, setTimeLeft] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  useEffect(() => {
    let cancelled = false;
    async function fetchData() {
      try {
        const bootstrap = await api.bootstrap();
        const elements = bootstrap.elements || [];
        if (!cancelled) setPlayers(elements);
        if (!cancelled) setTotalPlayers(elements.length);

        const events = bootstrap.events || [];
        const upcoming = events.filter((gw) => !gw.finished);
        if (!cancelled) setGameweeks(events);
        if (!cancelled) setUpcomingGWs(upcoming.length);

        try {
          const p = await api.plan();
          if (!cancelled) setPlan(p);
        } catch {
          // Plan not published yet.
        }

        const risers = elements.filter((p) => (p.cost_change_event || 0) > 0).length;
        const fallers = elements.filter((p) => (p.cost_change_event || 0) < 0).length;
        if (!cancelled) setPriceChanges(`${risers} up / ${fallers} down`);

        const health = await api.health();
        if (!cancelled) setSystemHealth(health.status || 'unknown');
      } catch (err) {
        if (!cancelled) setError('Failed to load dashboard data.');
      } finally {
        if (!cancelled) setLoading(false);
      }
    }

    fetchData();
    return () => {
      cancelled = true;
    };
  }, []);

  const changeOf = (p) => Number(p.cost_change_event || p.cost_change_start || 0);
  const allRising = players.filter((p) => changeOf(p) > 0).sort((a, b) => changeOf(b) - changeOf(a));
  const allFalling = players.filter((p) => changeOf(p) < 0).sort((a, b) => changeOf(a) - changeOf(b));
  const rising = allRising.slice(0, 6);
  const falling = allFalling.slice(0, 6);

  const chipsRemaining = plan?.chips_remaining || [];
  const recommendedChip = plan?.chip;

  const statCards = [
    {
      key: 'total-players',
      label: 'Total Players',
      value: totalPlayers,
      icon: Users,
      color: 'bg-blue-100 text-blue-600',
      loaded: totalPlayers !== null,
    },
    {
      key: 'upcoming-gws',
      label: 'Upcoming GWs',
      value: upcomingGWs,
      icon: Calendar,
      color: 'bg-green-100 text-green-600',
      loaded: upcomingGWs !== null,
    },
    {
      key: 'price-changes',
      label: 'Price Changes',
      value: priceChanges,
      icon: TrendingUp,
      color: 'bg-purple-100 text-purple-600',
      loaded: priceChanges !== null,
    },
    {
      key: 'system-health',
      label: 'System Health',
      value: systemHealth,
      icon: Activity,
      color: 'bg-orange-100 text-orange-600',
      loaded: systemHealth !== null,
    },
  ];

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-4xl font-display font-bold text-ink">FPL.bot Dashboard</h1>
          <p className="text-muted mt-1">
            Your Fantasy Premier League command centre. Live data from the Worker API.
          </p>
        </div>
      </div>

      {error && (
        <div className="bg-amber-50 border border-amber-200 rounded-xl p-6">
          <h2 className="text-lg font-bold text-amber-900 mb-2">Error</h2>
          <p className="text-amber-800">{error}</p>
        </div>
      )}

      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-6 mb-8">
        {statCards.map((card) => {
          const Icon = card.icon;
          return (
            <Card key={card.key} className="border-transparent">
              <div className="flex items-center justify-between">
                <div>
                  <p className="text-sm font-medium text-muted">{card.label}</p>
                  <p className="text-2xl font-bold text-ink">{card.value !== null && card.value !== undefined ? card.value : '—'}</p>
                </div>
                <div className={`w-10 h-10 rounded-xl flex items-center justify-center ${card.color}`}>
                  <Icon size={20} />
                </div>
              </div>
            </Card>
          );
        })}
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-8 mb-8">
        <Card>
          <div className="flex items-center justify-between mb-4">
            <h3 className="text-lg font-display font-bold text-ink flex items-center gap-2">
              <TrendingUp size={20} className="text-green-600" />
              'Must Have' — Rising in Value
            </h3>
            <span className="text-xs font-medium text-green-600 bg-green-50 px-2 py-1 rounded">
              {rising.length} risers
            </span>
          </div>
          {rising.length === 0 ? (
            <p className="text-sm text-muted text-center py-4">No price risers right now.</p>
          ) : (
            <ul className="space-y-3">
              {rising.map((p) => (
                <li key={p.id} className="flex items-center justify-between gap-3 py-2 border-b border-border/50 last:border-0">
                  <div className="flex items-center gap-3">
                    <span className="font-medium text-ink">{p.web_name}</span>
                    <span className="text-xs text-muted">{p.position} • {p.team_name}</span>
                  </div>
                  <div className="flex items-center gap-2">
                    <span className="text-xs font-mono text-green-600">+£{(changeOf(p) / 10).toFixed(1)}m</span>
                    <span className="text-xs font-mono text-muted">£{p.price}</span>
                  </div>
                </li>
              ))}
            </ul>
          )}
        </Card>

        <Card>
          <div className="flex items-center justify-between mb-4">
            <h3 className="text-lg font-display font-bold text-ink flex items-center gap-2">
              <TrendingDown size={20} className="text-rose-600" />
              Falling in Value
            </h3>
            <span className="text-xs font-medium text-rose-600 bg-rose-50 px-2 py-1 rounded">
              {allFalling.length} fallers
            </span>
          </div>
          {falling.length === 0 ? (
            <p className="text-sm text-muted text-center py-4">No price fallers right now.</p>
          ) : (
            <ul className="space-y-3">
              {falling.map((p) => (
                <li key={p.id} className="flex items-center justify-between gap-3 py-2 border-b border-border/50 last:border-0">
                  <div className="flex items-center gap-3">
                    <span className="font-medium text-ink">{p.web_name}</span>
                    <span className="text-xs text-muted">{p.position} • {p.team_name}</span>
                  </div>
                  <div className="flex items-center gap-2">
                    <span className="text-xs font-mono text-rose-600">-£{Math.abs(changeOf(p) / 10).toFixed(1)}m</span>
                    <span className="text-xs font-mono text-muted">£{p.price}</span>
                  </div>
                </li>
              ))}
            </ul>
          )}
        </Card>
      </div>
    </div>
  );
}
