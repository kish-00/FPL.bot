import React, { useEffect, useRef, useState } from 'react';
import { Link, useLocation, useNavigate } from 'react-router-dom';
import { useBootstrap, useSavedEntryId, setSavedEntryId, nextEvent, formatDeadline, formatPrice, elementTypeOf, POS } from '../lib/fpl';
import { Alert, Badge, Countdown, Section } from '../components/ui';
import { ArrowRight, Clock, TrendingDown, TrendingUp, Wand2, ShieldCheck } from 'lucide-react';

const SAMPLE_ENTRY = 123; // public entry used by the published demo plan

export function HomePage() {
  const navigate = useNavigate();
  const location = useLocation();
  const { data: bootstrap, loading, error } = useBootstrap();
  const savedEntryId = useSavedEntryId();
  const [value, setValue] = useState('');
  const [invalid, setInvalid] = useState(false);
  const inputRef = useRef(null);

  // "#lookup" (from the nav CTA) scrolls to and focuses the entry field.
  useEffect(() => {
    if (location.hash !== '#lookup') return;
    const t = setTimeout(() => {
      inputRef.current?.scrollIntoView({ behavior: 'smooth', block: 'center' });
      inputRef.current?.focus({ preventScroll: true });
    }, 60);
    return () => clearTimeout(t);
  }, [location.hash]);

  const events = bootstrap?.events || [];
  const elements = bootstrap?.elements || [];
  const next = nextEvent(events);

  const submit = (e) => {
    e.preventDefault();
    const n = parseInt(value, 10);
    if (!Number.isFinite(n) || n <= 0) {
      setInvalid(true);
      return;
    }
    setInvalid(false);
    setSavedEntryId(n);
    navigate(`/entry/${n}`);
  };

  // Price changes this gameweek only — the section heading promises "this
  // gameweek", so season-to-date movers must not be listed here.
  const changeOf = (p) => Number(p.cost_change_event || 0);
  const risers = elements
    .filter((p) => changeOf(p) > 0 && elementTypeOf(p))
    .sort((a, b) => changeOf(b) - changeOf(a))
    .slice(0, 6);
  const fallers = elements
    .filter((p) => changeOf(p) < 0 && elementTypeOf(p))
    .sort((a, b) => changeOf(a) - changeOf(b))
    .slice(0, 6);

  const movers = (list, tone) =>
    list.length === 0 ? (
      <p className="text-sm text-muted text-center py-6">Nothing moving right now.</p>
    ) : (
      <ul className="divide-y divide-border/70">
        {list.map((p) => (
          <li key={p.id} className="flex items-center justify-between gap-3 py-2.5">
            <div className="flex items-center gap-2 min-w-0">
              <span className="font-semibold text-ink truncate">{p.web_name}</span>
              <span className="text-xs text-muted whitespace-nowrap">
                {POS[elementTypeOf(p)]?.code} · {p.team_name}
              </span>
            </div>
            <div className="flex items-center gap-2 shrink-0">
              <Badge tone={tone}>{tone === 'success' ? '+' : '−'}£{(Math.abs(changeOf(p)) / 10).toFixed(1)}m</Badge>
              <span className="text-sm text-ink font-medium w-12 text-right">{formatPrice(p.now_cost).replace('m', '')}</span>
            </div>
          </li>
        ))}
      </ul>
    );

  return (
    <div className="space-y-8">
      {error && (
        <Alert tone="danger" title="Couldn't load live FPL data">
          The data service didn't respond. <button type="button" className="underline font-semibold" onClick={() => window.location.reload()}>Try again</button> —
          your entry ID lookup may still work.
        </Alert>
      )}

      {/* ── Hero: identify yourself, see the deadline ───────────────── */}
      <section className="grid lg:grid-cols-[1.5fr_1fr] gap-6" aria-labelledby="hero-title">
        <div className="relative overflow-hidden rounded-2xl bg-accent text-white p-6 sm:p-10 shadow-card">
          <div
            className="pointer-events-none absolute -top-24 -right-16 w-72 h-72 rounded-full opacity-25 blur-3xl"
            style={{ background: 'radial-gradient(circle, #00e07a 0%, transparent 70%)' }}
            aria-hidden="true"
          />
          <div className="relative">
            <p className="text-xs font-semibold uppercase tracking-wider text-white/70">Free · No login · Live FPL data</p>
            <h1 id="hero-title" className="page-title text-white mt-3 max-w-2xl">
              Plan the gameweek with your actual squad
            </h1>
            <p className="mt-3 text-white/85 max-w-xl text-base">
              Type your FPL entry ID to see your team the way FPL.bot sees it: transfers priced with hit
              costs, a captain picked by expected points, and a plan that explains itself.
            </p>

            <form onSubmit={submit} className="mt-7 max-w-xl" noValidate>
              <label htmlFor="lookup" className="block text-sm font-semibold text-white">
                FPL entry ID
              </label>
              <div className="mt-2 flex flex-col sm:flex-row gap-3">
                <input
                  ref={inputRef}
                  id="lookup"
                  name="entry"
                  type="text"
                  inputMode="numeric"
                  autoComplete="off"
                  placeholder="e.g. 123456"
                  value={value}
                  onChange={(e) => {
                    setValue(e.target.value);
                    setInvalid(false);
                  }}
                  aria-invalid={invalid}
                  aria-describedby="lookup-help"
                  className="input-field flex-1 bg-white/95 border-transparent text-ink placeholder:text-muted/80"
                />
                <button type="submit" className="btn btn-primary btn-lg bg-white text-accent hover:bg-white/90 sm:w-auto">
                  Find my team <ArrowRight size={18} aria-hidden="true" />
                </button>
              </div>
              <p id="lookup-help" className={`mt-2 text-xs ${invalid ? 'text-amber-200 font-semibold' : 'text-white/70'}`}>
                {invalid
                  ? 'Enter the number from your team URL — digits only.'
                  : 'It’s the number in the URL on the FPL “Points” page (…/entry/123456/event/…). Remembered only in this browser.'}
              </p>
              <div className="mt-3 flex flex-wrap items-center gap-x-4 gap-y-1 text-xs text-white/70">
                {savedEntryId && (
                  <Link to={`/entry/${savedEntryId}`} className="inline-flex items-center gap-1 font-semibold text-white underline underline-offset-2">
                    Continue with entry #{savedEntryId} <ArrowRight size={12} aria-hidden="true" />
                  </Link>
                )}
                <button
                  type="button"
                  onClick={() => navigate(`/entry/${SAMPLE_ENTRY}`)}
                  className="underline underline-offset-2 hover:text-white"
                >
                  Try the example team
                </button>
              </div>
            </form>
          </div>
        </div>

        <div className="card flex flex-col justify-between gap-4">
          <div>
            <p className="eyebrow flex items-center gap-2">
              <Clock size={14} aria-hidden="true" /> Next deadline
            </p>
            {next ? (
              <>
                <p className="mt-2 text-2xl font-bold text-ink font-display">Gameweek {next.id}</p>
                <p className="text-sm text-muted mt-0.5">{formatDeadline(next.deadline_time)} · your local time</p>
              </>
            ) : (
              <p className="mt-2 text-lg text-muted">{loading ? 'Loading gameweek…' : 'No upcoming deadline found'}</p>
            )}
          </div>
          <div>
            {next && <Countdown to={next.deadline_time} />}
          </div>
          <p className="text-xs text-muted border-t border-border pt-4">
            Plans roll forward to the next gameweek automatically once a deadline passes.
          </p>
        </div>
      </section>

      {/* ── What you get ─────────────────────────────────────────────── */}
      <section aria-labelledby="what-title">
        <h2 id="what-title" className="sr-only">What FPL.bot does</h2>
        <div className="grid md:grid-cols-3 gap-4">
          {[
            {
              icon: ArrowRight,
              title: 'Transfers that respect the rules',
              body: 'Free transfers first, then −4 points for each extra move. Moves you can’t afford, or that lose points, are never suggested.',
              to: savedEntryId ? '/transfers' : '/transfers',
            },
            {
              icon: ShieldCheck,
              title: 'Captain by expected points',
              body: 'Your squad ranked by FPL’s expected points for the next fixture — with the difficulty rating shown next to every pick.',
              to: savedEntryId ? `/entry/${savedEntryId}` : '/#lookup',
            },
            {
              icon: Wand2,
              title: 'A weekly plan, with reasons',
              body: 'Chip timing, transfers and captaincy published each gameweek with the reasoning behind every call.',
              to: '/agent',
            },
          ].map(({ icon: Icon, title, body, to }) => (
            <Link key={title} to={to} className="card flex gap-4 items-start hover:shadow-card-hover transition-shadow">
              <span className="w-10 h-10 rounded-lg bg-accent-soft text-accent flex items-center justify-center shrink-0">
                <Icon size={20} aria-hidden="true" />
              </span>
              <div>
                <h3 className="font-bold text-ink">{title}</h3>
                <p className="text-sm text-muted mt-1">{body}</p>
              </div>
            </Link>
          ))}
        </div>
      </section>

      {/* ── Price movers (live, league-wide) ────────────────────────── */}
      <section className="grid lg:grid-cols-2 gap-4" aria-label="Price changes this gameweek">
        <Section title="Rising in value" subtitle="Price changes this gameweek — selling now locks in the profit" flush>
          {loading ? (
            <div className="px-5 pb-5 space-y-2">{[0, 1, 2, 3].map((i) => <div key={i} className="skeleton h-8" />)}</div>
          ) : (
            <div className="px-5 pb-4">{movers(risers, 'success')}</div>
          )}
        </Section>
        <Section title="Falling in value" subtitle="Consider selling before the next drop" flush>
          {loading ? (
            <div className="px-5 pb-5 space-y-2">{[0, 1, 2, 3].map((i) => <div key={i} className="skeleton h-8" />)}</div>
          ) : (
            <div className="px-5 pb-4">{movers(fallers, 'danger')}</div>
          )}
        </Section>
      </section>

      {/* ── New players ─────────────────────────────────────────────── */}
      <section className="card-flat flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h2 className="section-title">New to FPL and building a first squad?</h2>
          <p className="text-sm text-muted mt-1">
            The squad builder drafts a £100m starting XV from scratch — a quick preview, not a personal plan.
          </p>
        </div>
        <Link to="/squad" className="btn btn-secondary btn-sm shrink-0">
          Open squad builder <ArrowRight size={14} aria-hidden="true" />
        </Link>
      </section>
    </div>
  );
}
