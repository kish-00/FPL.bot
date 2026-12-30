import React, { useState, useEffect } from 'react';
import { useNavigate } from 'react-router-dom';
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
  const navigate = useNavigate();

  useEffect(() => {
    let cancelled = false;
    async function fetchData() {
      try {
        // Bootstrap gives us players (with price changes) + gameweeks (with deadlines) in one call.
        const bootstrap = await api.bootstrap();
        const elements = bootstrap.elements || [];
        if (!cancelled) setPlayers(elements);
        if (!cancelled) setTotalPlayers(elements.length);

        const events = bootstrap.events || [];
        const upcoming = events.filter((gw) => !gw.finished);
        if (!cancelled) setGameweeks(events);
        if (!cancelled) setUpcomingGWs(upcoming.length);

        // Latest agent plan (deadline, chips, chip recommendation). May 404 if not yet published.
        try {
          const p = await api.plan();
          if (!cancelled) setPlan(p);
        } catch {
          // Plan not published yet — deadline/chips fall back to gameweek data below.
        }

        // Compute price changes from the already-fetched bootstrap data
        // (cost_change_event / cost_change_start are in tenths of £1m).
        const risers = elements.filter((p) => (p.cost_change_event || 0) > 0).length;
        const fallers = elements.filter((p) => (p.cost_change_event || 0) < 0).length;
        if (!cancelled) setPriceChanges(`${risers} up / ${fallers} down`);

        const health = await api.health();
        if (!cancelled) setSystemHealth(health.status || 'unknown');
      } catch (err) {
        if (!cancelled) setError('Failed to load dashboard data. Is the Worker API running?');
      } finally {
        if (!cancelled) setLoading(false);
      }
    }

    fetchData();
    return () => {
      cancelled = true;
    };
  }, []);

  // ── Countdown to the approaching deadline ──────────────────────────────
  // Prefer the published plan deadline, fall back to the next gameweek deadline.
  const nextGw = gameweeks.find((gw) => !gw.finished && gw.is_next) || gameweeks.find((gw) => !gw.finished);
  const deadline = plan?.deadline || nextGw?.deadline_time;
  const deadlineLabel = nextGw ? `GW ${nextGw.id} deadline` : 'Next deadline';

  useEffect(() => {
    if (!deadline) return;
    const tick = () => {
      const diff = new Date(deadline).getTime() - Date.now();
      setTimeLeft(diff > 0 ? diff : 0);
    };
    tick();
    const interval = setInterval(tick, 1000);
    return () => clearInterval(interval);
  }, [deadline]);

  const formatCountdown = (ms) => {
    if (!ms || ms <= 0) return '00:00:00';
    const totalSeconds = Math.floor(ms / 1000);
    const days = Math.floor(totalSeconds / 86400);
    const hours = Math.floor((totalSeconds % 86400) / 3600);
    const minutes = Math.floor((totalSeconds % 3600) / 60);
    const seconds = totalSeconds % 60;
    if (days > 0) {
      return `${days}d ${String(hours).padStart(2, '0')}:${String(minutes).padStart(2, '0')}:${String(seconds).padStart(2, '0')}`;
    }
    return `${String(hours).padStart(2, '0')}:${String(minutes).padStart(2, '0')}:${String(seconds).padStart(2, '0')}`;
  };

  // ── Price movers ───────────────────────────────────────────────────────
  // FPL `cost_change_event` / `cost_change_start` are in tenths of £1m.
  const changeOf = (p) => Number(p.cost_change_event || p.cost_change_start || 0);
  const allRising = players.filter((p) => changeOf(p) > 0).sort((a, b) => changeOf(b) - changeOf(a));
  const allFalling = players.filter((p) => changeOf(p) < 0).sort((a, b) => changeOf(a) - changeOf(b));
  const rising = allRising.slice(0, 6);
  const falling = allFalling.slice(0, 6);

  // ── Chip strategy ─────────────────────────────────────────────────────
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

  if (error) {
    return (
      <div className="space-y-6">
        <div className="bg-amber-50 border border-amber-200 rounded-xl p-6">
          <h2 className="text-lg font-bold text-amber-900">Dashboard unavailable</h2>
          <p className="text-amber-800 mt-2">{error}</p>
          <p className="text-sm text-amber-700 mt-2">
            The Worker API may be down. Try again later or run locally:
            <br />
            <code className="font-mono text-sm">fplbot agent plan --gameweek 17 --confirm</code>
          </p>
        </div>
      </div>
    );
  }

  return (
    <div>
      <div className="mb-8">
        <h1 className="text-4xl font-display font-bold text-ink">FPL.bot</h1>
        <p className="text-muted mt-2">
          Autonomous Fantasy Premier League agent — transfers, captaincy, chip timing, and gameweek
          plans with explainable rationales. Powered by CBC MILP optimization and live FPL data.
        </p>
        <p className="text-muted mt-2">
          <a
            href="/agent"
            className="text-accent hover:underline font-medium"
          >
            View the public agentic site →
          </a>
        </p>
      </div>

      {/* ── Deadline countdown (prominent) ────────────────────────────── */}
      <Card className="border-accent/20 mb-8">
        <div className="flex flex-col md:flex-row md:items-center justify-between gap-4">
          <div>
            <h3 className="text-lg font-display font-bold text-ink flex items-center gap-2">
              <Clock size={20} className="text-accent" />
              {deadlineLabel}
            </h3>
            <p className="text-muted mt-1">
              {timeLeft == null
                ? 'Deadline data loading…'
                : timeLeft === 0
                  ? 'Deadline passed'
                  : `Transfer deadline in ${formatCountdown(timeLeft)}`}
            </p>
          </div>
          <div className="text-right">
            <div className="text-3xl font-mono font-bold text-ink">{formatCountdown(timeLeft)}</div>
            <p className="text-xs text-muted mt-1">{timeLeft == null ? '…' : timeLeft === 0 ? 'passed' : 'up to kickoff'}</p>
          </div>
        </div>
      </Card>

      {loading ? (
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-6 mb-8">
          {statCards.map((s) => (
            <Card key={s.key} className="border-transparent">
              <Skeleton className="h-16 w-24 mb-4" />
              <Skeleton className="h-8 w-32" />
            </Card>
          ))}
        </div>
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-6 mb-8">
          {statCards.map((s) => (
            <Card key={s.key} className="border-transparent">
              <div className="flex items-center justify-between">
                <div>
                  <p className="text-sm font-medium text-muted">{s.label}</p>
                  <p className="text-2xl font-bold text-ink">{s.value}</p>
                </div>
                <div className={`w-10 h-10 rounded-xl flex items-center justify-center ${s.color}`}>
                  <s.icon size={20} />
                </div>
              </div>
            </Card>
          ))}
        </div>
      )}

      {/* ── Players moving in value (must-have + falling) ─────────────── */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-8 mb-8">
        <Card>
          <div className="flex items-center justify-between mb-4">
            <h3 className="text-lg font-display font-bold text-ink flex items-center gap-2">
              <TrendingUp size={20} className="text-green-600" />
              'Must Have' — Rising in Value
            </h3>
            <span className="text-xs font-medium text-green-600 bg-green-50 px-2 py-1 rounded">
              {allRising.length} risers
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

      {/* ── Chip strategy ─────────────────────────────────────────────── */}
      <Card className="mb-8">
        <h3 className="text-lg font-display font-bold text-ink mb-4 flex items-center gap-2">
          <ShieldCheck size={20} className="text-accent" />
          Chip Strategy
        </h3>
        <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
          <div>
            <p className="text-sm font-medium text-muted mb-2">Available chips</p>
            <div className="flex flex-wrap gap-2">
              {chipsRemaining.length > 0 ? (
                chipsRemaining.map((chip) => (
                  <span key={chip} className="px-3 py-1.5 rounded-full border border-border text-xs font-medium bg-white text-ink">
                    {chip}
                  </span>
                ))
              ) : (
                <span className="text-xs text-muted">No chip data published yet</span>
              )}
            </div>
          </div>
          <div>
            <p className="text-sm font-medium text-muted mb-2">Agent recommendation</p>
            <div className="bg-slateLight rounded-xl p-4 border border-border">
              {recommendedChip ? (
                <>
                  <p className="text-sm font-medium text-ink">
                    {recommendedChip.chip ? (
                      <>
                        Use <span className="font-bold">{recommendedChip.chip}</span>
                      </>
                    ) : (
                      'Hold all chips'
                    )}
                  </p>
                  {recommendedChip.why && (
                    <p className="text-xs text-muted mt-1">{recommendedChip.why}</p>
                  )}
                  {recommendedChip.expected_value != null && (
                    <p className="text-xs text-muted mt-1">
                      Expected uplift: +{((recommendedChip.expected_value || 0) - (recommendedChip.baseline_value || 0)).toFixed(1)} pts
                    </p>
                  )}
                </>
              ) : (
                <p className="text-sm text-muted">No chip recommendation published yet.</p>
              )}
            </div>
          </div>
        </div>
      </Card>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-8">
        <Card>
          <h3 className="text-lg font-display font-bold text-ink mb-4 flex items-center gap-2">
            <Bot size={20} className="text-accent" />
            About the Agent
          </h3>
          <div className="space-y-3 text-sm">
            <p className="text-muted">
              FPL.bot is an autonomous agent for Fantasy Premier League management. It observes live
              FPL data, orients to your squad state, decides transfers/captaincy/chips with
              explainable rationales, and acts by publishing a weekly plan.
            </p>
            <p className="text-muted">
              The public agentic site at <a href="/agent" className="text-accent hover:underline">/agent</a>
              declares a conforming <code className="text-xs bg-slate-light px-1.5 rounded">agent-network.json</code>
              descriptor and serves the latest plan via the Worker API.
            </p>
          </div>
        </Card>

        <Card>
          <h3 className="text-lg font-display font-bold text-ink mb-4 flex items-center gap-2">
            <Activity size={20} className="text-accent" />
            System Status
          </h3>
          <div className="space-y-4">
            <div className="flex items-center justify-between py-2 border-b border-border/50 last:border-0">
              <span className="text-sm text-muted">Worker API</span>
              <span className="text-xs font-medium">
                {systemHealth === 'ok' ? 'Online' : 'Offline'}
              </span>
            </div>
            <div className="flex items-center justify-between py-2 border-b border-border/50 last:border-0">
              <span className="text-sm text-muted">CBC Solver</span>
              <span className="text-xs font-medium text-muted">Available (agent-side)</span>
            </div>
            <div className="flex items-center justify-between py-2 border-b border-border/50 last:border-0">
              <span className="text-sm text-muted">ML Models</span>
              <span className="text-xs font-medium text-muted">Available (agent-side)</span>
            </div>
          </div>
        </Card>
      </div>

      {/* ── Look up an FPL entry ── */}
      <Card className="mb-8">
        <h3 className="text-lg font-display font-bold text-ink mb-4 flex items-center gap-2">
          <Bot size={20} className="text-accent" />
          Look Up an Entry
        </h3>
        <p className="text-sm text-muted mb-4">
          View a public FPL entry's squad, bank, and free transfers via the Worker's
          <code className="text-xs bg-slate-light px-1.5 rounded">/api/entry/&lt;id&gt;</code> proxy.
        </p>
        <div className="flex flex-col sm:flex-row gap-3 max-w-sm">
          <input
            id="entry-id"
            type="number"
            placeholder="Entry ID (e.g. 123456)"
            className="flex-1 px-3 py-2 border border-border rounded-xl text-sm focus:outline-none focus:ring-2 focus:ring-accent"
          />
          <button
            onClick={() => {
              const id = document.getElementById('entry-id');
              if (id?.value) navigate(`/entry/${id.value}`);
            }}
            className="btn-primary px-4"
          >
            Go
          </button>
          <p className="text-xs text-muted mt-2">
            Uses the Worker's public /api/entry/{id} proxy — no authentication needed.
          </p>
        </div>
      </Card>
    </div>
  );
}
