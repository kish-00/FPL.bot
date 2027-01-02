import React, { useEffect, useMemo, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { api, WORKER_URL } from '../lib/api';
import {
  useBootstrap,
  useEntry,
  useFixtures,
  useSavedEntryId,
  nextEvent,
  formatDeadline,
  formatPoints,
  formatPrice,
  indexPlayers,
  teamMap,
  fixturesForEvent,
  availability,
  POS_TONE,
  elementTypeOf,
} from '../lib/fpl';
import { buildLineup, captainReason } from '../lib/lineup';
import { Alert, Badge, EmptyState, FdrBadge, PageHeader, Section, Skeleton, Spinner, Stat } from '../components/ui';
import { Bot, CalendarClock, ShieldCheck } from 'lucide-react';

const CHIP_LABEL = { Wildcard: 'Wildcard', 'Free Hit': 'Free Hit', 'Bench Boost': 'Bench Boost', 'Triple Captain': 'Triple Captain' };

export function AgentPage() {
  const navigate = useNavigate();
  const { data: bootstrap } = useBootstrap();
  const { data: fixtures } = useFixtures();
  const savedEntryId = useSavedEntryId();
  const { entry, loading: entryLoading, error: entryError } = useEntry(savedEntryId);
  const [descriptor, setDescriptor] = useState(null);
  const [plan, setPlan] = useState(null);
  const [planState, setPlanState] = useState('loading'); // loading | ready | missing | error
  const [planError, setPlanError] = useState('');

  // Public agent-network descriptor (conformance artifact for the challenge).
  useEffect(() => {
    fetch('/agent-network.json')
      .then((r) => (r.ok ? r.json() : null))
      .then(setDescriptor)
      .catch(() => setDescriptor(null));
  }, []);

  useEffect(() => {
    let cancelled = false;
    api
      .plan()
      .then((data) => {
        if (cancelled) return;
        setPlan(data);
        setPlanState('ready');
      })
      .catch((err) => {
        if (cancelled) return;
        setPlanError(err.message);
        setPlanState(String(err.message).includes('404') ? 'missing' : 'error');
      });
    return () => {
      cancelled = true;
    };
  }, []);

  const plannedEvent = useMemo(() => nextEvent(bootstrap?.events || []), [bootstrap]);
  const isStale = Boolean(plan && plannedEvent && Number(plan.gameweek) < Number(plannedEvent.id));
  const reasons = useMemo(
    () => (plan?.rationale_summary ? plan.rationale_summary.split(/\s*\|\s*/).filter(Boolean) : []),
    [plan],
  );

  const playersById = useMemo(() => indexPlayers(bootstrap?.elements), [bootstrap]);
  const teams = useMemo(() => teamMap(bootstrap?.teams), [bootstrap]);
  const fixturesMap = useMemo(
    () => fixturesForEvent(fixtures || [], plannedEvent?.id),
    [fixtures, plannedEvent],
  );

  const squad = useMemo(
    () => (entry?.picks || []).map((pk) => playersById.get(Number(pk.element))).filter(Boolean),
    [entry, playersById],
  );
  const lineup = useMemo(
    () =>
      savedEntryId && squad.length === 15
        ? buildLineup({ squad, teams, fixturesMap })
        : null,
    [savedEntryId, squad, teams, fixturesMap],
  );

  const agents = descriptor?.agents || [];
  const manager = agents.find((a) => a.type === 'manager');
  const specialists = agents.filter((a) => a.type === 'specialist');

  const chipLabel = plan?.chip?.chip ? CHIP_LABEL[plan.chip.chip] || plan.chip.chip : plan ? 'Hold' : '—';

  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow="Weekly Plan"
        title="The gameweek plan"
        subtitle="Your own lineup, bench order, captain and vice — plus the agent's published plan with the reasoning behind each call. Recommendations only; nothing is ever changed on your FPL account."
      >
        {plannedEvent && (
          <Badge tone="neutral" className="px-3 py-1.5 text-xs">
            <CalendarClock size={14} aria-hidden="true" /> Next deadline: GW {plannedEvent.id}
            {plannedEvent.deadline_time ? ` · ${formatDeadline(plannedEvent.deadline_time)}` : ''}
          </Badge>
        )}
      </PageHeader>

      {/* ── Your plan (computed for the visitor's saved entry) ──────── */}
      <Section
        title="Your gameweek plan"
        subtitle={
          savedEntryId
            ? `Computed in your browser for entry #${savedEntryId} from FPL's expected points — highest-xP legal lineup, bench in substitution order, captain by expected points with the easier fixture as tie-break.`
            : 'Computed in your browser from your saved squad — no login, nothing leaves this page.'
        }
        action={
          savedEntryId ? (
            <Link to="/transfers" className="btn btn-secondary btn-sm">
              Get transfer suggestions
            </Link>
          ) : null
        }
      >
        {!savedEntryId ? (
          <Alert tone="info" title="Add your team to see your own lineup, bench and captaincy">
            Enter your FPL entry ID on the{' '}
            <Link to="/#lookup" className="underline font-semibold">home page</Link> — it's the number in the URL on the
            FPL “Points” page. It is remembered only in this browser.
          </Alert>
        ) : entryLoading ? (
          <Spinner label={`Loading entry #${savedEntryId}…`} />
        ) : entryError || !entry ? (
          <Alert tone="warning" title={`Couldn’t load entry #${savedEntryId}`}>
            {entryError?.message || 'The entry could not be resolved from the public FPL API.'}
          </Alert>
        ) : !plannedEvent ? (
          <Spinner label="Loading the gameweek…" />
        ) : !lineup ? (
          <EmptyState title="This entry has no squad picks yet" />
        ) : (
          <div className="space-y-5">
            <div className="grid grid-cols-2 lg:grid-cols-4 gap-3">
              <Stat label="Formation" value={lineup.formation} hint={`Gameweek ${plannedEvent.id}`} />
              <Stat
                label="Captain"
                value={lineup.captain?.player.web_name || '—'}
                hint={captainReason(lineup.captain)}
                tone="accent"
              />
              <Stat label="Vice-captain" value={lineup.vice?.player.web_name || '—'} hint={captainReason(lineup.vice)} />
              <Stat
                label="Expected points"
                value={formatPoints(lineup.totalXp)}
                hint="Starting XI + captain, next fixture"
              />
            </div>

            {lineup.unavailableInSquad.length > 0 && (
              <p className="text-xs text-muted">
                Bench includes {lineup.unavailableInSquad.length} unavailable player
                {lineup.unavailableInSquad.length > 1 ? 's' : ''} (
                {lineup.unavailableInSquad.map((u) => u.player.web_name).join(', ')}) — they can't be substituted on.
              </p>
            )}

            <div className="overflow-x-auto">
              <table className="tbl">
                <caption className="sr-only">Suggested starting XI and bench for the next gameweek</caption>
                <thead>
                  <tr>
                    <th scope="col">Pos</th>
                    <th scope="col">Player</th>
                    <th scope="col" className="hidden sm:table-cell">Club</th>
                    <th scope="col" className="num">Price</th>
                    <th scope="col" className="num">xP</th>
                    <th scope="col">Fixture</th>
                    <th scope="col" className="hidden md:table-cell">Kickoff</th>
                  </tr>
                </thead>
                <tbody>
                  <tr className="group-row">
                    <td colSpan={7}>Starting XI</td>
                  </tr>
                  {lineup.starters.map(({ player, fx }) => {
                    const isCaptain = captainOf(lineup, player);
                    const isVice = lineup.vice?.player.id === player.id;
                    const avail = availability(player);
                    return (
                      <tr key={player.id} className={isCaptain ? 'bg-accent-soft/50' : undefined}>
                        <td>
                          <span className={`badge ${POS_TONE[elementTypeOf(player)] || 'badge-neutral'}`}>
                            {posCodeOf(player)}
                          </span>
                        </td>
                        <td>
                          <span className="font-semibold text-ink">{player.web_name}</span>
                          {isCaptain && <Badge tone="accent" className="ml-1.5">C</Badge>}
                          {isVice && <Badge tone="neutral" className="ml-1.5">V</Badge>}
                          {!avail.ok && (
                            <span className="text-2xs font-semibold uppercase tracking-wide text-warning ml-1.5">
                              {availability(player).label}
                            </span>
                          )}
                        </td>
                        <td className="hidden sm:table-cell text-muted">{player.team_name}</td>
                        <td className="num">{formatPrice(player.now_cost)}</td>
                        <td className="num text-accent">{formatPoints(player.ep_next)}</td>
                        <td className="whitespace-nowrap">
                          {fx ? (
                            <span className="inline-flex items-center gap-2">
                              <span className="text-ink font-medium">{fx.opponent}</span>
                              <span className="text-xs text-muted">({fx.venue})</span>
                              <FdrBadge n={fx.difficulty} />
                            </span>
                          ) : (
                            <span className="text-xs text-muted">No fixture</span>
                          )}
                        </td>
                        <td className="hidden md:table-cell text-muted text-xs whitespace-nowrap">
                          {fx?.kickoff ? formatDeadline(fx.kickoff) : '—'}
                        </td>
                      </tr>
                    );
                  })}
                  <tr className="group-row">
                    <td colSpan={7}>Bench (substitution order)</td>
                  </tr>
                  {lineup.bench.map(({ player, fx }) => (
                    <tr key={player.id} className="text-muted">
                      <td>
                        <span className={`badge ${POS_TONE[elementTypeOf(player)] || 'badge-neutral'}`}>
                          {posCodeOf(player)}
                        </span>
                      </td>
                      <td className="font-medium text-ink/80">{player.web_name}</td>
                      <td className="hidden sm:table-cell">{player.team_name}</td>
                      <td className="num">{formatPrice(player.now_cost)}</td>
                      <td className="num">{formatPoints(player.ep_next)}</td>
                      <td className="whitespace-nowrap">
                        {fx ? (
                          <span className="inline-flex items-center gap-2">
                            {fx.opponent} <span className="text-xs">({fx.venue})</span> <FdrBadge n={fx.difficulty} />
                          </span>
                        ) : (
                          <span className="text-xs">No fixture</span>
                        )}
                      </td>
                      <td className="hidden md:table-cell text-xs whitespace-nowrap">
                        {fx?.kickoff ? formatDeadline(fx.kickoff) : '—'}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>

            {/* ── Captaincy review ─────────────────────────────────── */}
            <div>
              <h3 className="section-title mb-2">Captain review</h3>
              <p className="text-sm text-muted mb-3">
                Your viable picks, ranked. The armband doubles the captain's points; the vice-captain steps in if the
                captain doesn't play.
              </p>
              <ol className="grid sm:grid-cols-2 lg:grid-cols-4 gap-3">
                {lineup.alternatives.map(({ player, fx }, i) => (
                  <li key={player.id} className={`card-flat ${i === 0 ? 'border-accent ring-1 ring-accent' : ''}`}>
                    <div className="flex items-center justify-between gap-2">
                      <span className="font-semibold text-ink truncate">
                        {i + 1}. {player.web_name}
                      </span>
                      <span className="text-lg font-bold text-ink">{formatPoints(player.ep_next)}</span>
                    </div>
                    <p className="text-xs text-muted mt-1">
                      {i === 0 ? 'Captain · ' : i === 1 ? 'Vice-captain · ' : 'Alternative · '}
                      {captainReason({ player, fx })}
                    </p>
                  </li>
                ))}
              </ol>
            </div>
          </div>
        )}
      </Section>

      {/* ── Published agent plan (a demo, not the visitor's team) ────── */}
      <section aria-labelledby="published-plan-title" className="space-y-5">
        <header className="flex flex-col gap-3 sm:flex-row sm:items-end sm:justify-between">
          <div>
            <h2 id="published-plan-title" className="section-title">Published agent plan — a demo, not your team</h2>
            <p className="text-sm text-muted mt-1 max-w-3xl">
              The full agent loop (transfers, captaincy, chip timing) published with its reasoning. It is computed for{' '}
              <strong className="text-ink">entry #{plan?.entry_id ?? '…'}</strong>, the demo team the agent runs each
              gameweek — your own plan is above.
            </p>
          </div>
          {plan?.entry_id && (
            <Link to={`/entry/${plan.entry_id}`} className="btn btn-secondary btn-sm shrink-0">
              View entry #{plan.entry_id}
            </Link>
          )}
        </header>
        {planState === 'loading' && (
          <div className="grid grid-cols-2 lg:grid-cols-5 gap-3">
            {[0, 1, 2, 3, 4].map((i) => (
              <Skeleton key={i} className="h-24" />
            ))}
          </div>
        )}

        {planState === 'missing' && (
          <EmptyState icon={Bot} title="No plan has been published yet">
            The agent publishes a fresh plan each gameweek once its owner has run it for their entry.
          </EmptyState>
        )}

        {planState === 'error' && (
          <Alert tone="danger" title="Couldn’t load the published plan">
            {planError} — <button type="button" className="underline font-semibold" onClick={() => window.location.reload()}>retry</button>
          </Alert>
        )}

        {planState === 'ready' && plan && (
          <div className="space-y-5">
            {isStale && (
              <Alert tone="warning" title={`This plan is for Gameweek ${plan.gameweek} — the next deadline is Gameweek ${plannedEvent?.id}`}>
                A newer plan is published once the agent runs again. Fixture and form data may have changed since it was computed.
              </Alert>
            )}
            {plan.placeholder_squad && (
              <Alert tone="warning" title="Computed from a placeholder squad — not a personal plan">
                {plan.squad_note ? (
                  <>
                    <p className="mt-1 text-xs text-muted">{plan.squad_note}</p>
                    <p className="mt-1 text-sm text-muted">No real entry could be read when this plan was produced, so treat the transfers as illustrative.</p>
                  </>
                ) : (
                  <p className="mt-1 text-sm text-muted">No real entry could be read when this plan was produced, so treat the transfers as illustrative.</p>
                )}
              </Alert>
            )}

            <div className="grid grid-cols-2 lg:grid-cols-5 gap-3">
              <Stat label="Gameweek" value={plan.gameweek ?? '—'} />
              <Stat
                label="Computed for"
                value={plan.entry_id ? `Entry #${plan.entry_id}` : '—'}
                hint={plan.squad_source === 'public-picks' ? 'Real squad (public data)' : plan.squad_source || ''}
              />
              <Stat label="Captain" value={plan.captain?.player || '—'} hint={plan.captain?.score != null ? `score ${formatPoints(plan.captain.score, 2)}` : ''} tone="accent" />
              <Stat
                label="Transfers"
                value={plan.transfers?.length ?? 0}
                hint={/hit/i.test(plan.rationale_summary || '') ? (plan.rationale_summary.match(/-?\d+pt hit/i) || [''])[0] : 'No points hit'}
              />
              <Stat label="Chip" value={chipLabel} hint={plan.chip?.why || (plan.chip ? '' : 'Hold — no chip improves the value')} />
            </div>

            <div className="grid lg:grid-cols-[1.2fr_1fr] gap-6 items-start">
              <Section
                title="Transfers"
                subtitle={plan.transfers?.length ? 'Out → in, with the cost difference' : 'The agent recommends holding this week'}
                flush={Boolean(plan.transfers?.length)}
              >
                {plan.transfers?.length ? (
                  <div className="overflow-x-auto">
                    <table className="tbl">
                      <caption className="sr-only">Transfers in the published plan</caption>
                      <thead>
                        <tr>
                          <th scope="col">Out</th>
                          <th scope="col" aria-label="Replace with" />
                          <th scope="col">In</th>
                          <th scope="col" className="num">Cost</th>
                        </tr>
                      </thead>
                      <tbody>
                        {plan.transfers.map((t, i) => (
                          <tr key={i}>
                            <td className="text-muted line-through whitespace-nowrap">{t.player_out}</td>
                            <td className="text-muted" aria-hidden="true">→</td>
                            <td className="font-semibold text-ink whitespace-nowrap">{t.player_in}</td>
                            <td className="num">
                              {Math.abs(Number(t.cost_delta) || 0) < 0.05
                                ? '£0.0m'
                                : `${Number(t.cost_delta) > 0 ? '+' : '−'}£${Math.abs(Number(t.cost_delta)).toFixed(1)}m`}
                            </td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                ) : (
                  <EmptyState title="No transfers recommended" />
                )}
              </Section>

              <Section title="Why this plan" subtitle="The agent’s rationale, one point per line">
                {reasons.length ? (
                  <ol className="space-y-2.5">
                    {reasons.map((r, i) => (
                      <li key={i} className="flex gap-3 text-sm">
                        <span className="w-6 h-6 rounded-full bg-accent-soft text-accent text-xs font-bold flex items-center justify-center shrink-0 mt-0.5">
                          {i + 1}
                        </span>
                        <span className="text-ink">{r}</span>
                      </li>
                    ))}
                  </ol>
                ) : (
                  <p className="text-sm text-muted">No rationale was published with this plan.</p>
                )}
                {Array.isArray(plan.chips_remaining) && (
                  <p className="mt-4 pt-4 border-t border-border text-xs text-muted">
                    Chips still available for this entry:{' '}
                    {plan.chips_remaining.length ? (
                      <span className="font-medium text-ink">{plan.chips_remaining.map((c) => CHIP_LABEL[c] || c).join(', ')}</span>
                    ) : (
                      <span className="font-medium text-ink">none reported</span>
                    )}
                  </p>
                )}
              </Section>
            </div>

            <details className="text-sm">
              <summary className="font-semibold text-ink cursor-pointer">Running the full solver for your own entry</summary>
              <p className="mt-3 text-muted">
                The dashboard reads published plans; the solver itself runs locally so your entry never leaves your machine
                beyond public FPL reads. With the CLI installed, run{' '}
                <code className="font-mono text-xs bg-neutral-soft px-1 rounded">fplbot agent plan --entry-id &lt;ID&gt;</code> for a dry
                run, and publish with <code className="font-mono text-xs bg-neutral-soft px-1 rounded">--confirm</code> once{' '}
                <code className="font-mono text-xs bg-neutral-soft px-1 rounded">FPLBOT_PUBLISH_URL</code> and{' '}
                <code className="font-mono text-xs bg-neutral-soft px-1 rounded">FPLBOT_API_TOKEN</code> are set.
              </p>
            </details>
          </div>
        )}
      </section>

      {/* ── Agent network (challenge conformance) ─────────────────── */}
      <details className="card-flat text-sm">
        <summary className="flex items-center gap-2 font-semibold text-ink cursor-pointer">
          <ShieldCheck size={16} className="text-accent" aria-hidden="true" /> For developers — agent network descriptor
        </summary>
        {descriptor ? (
          <div className="mt-4 space-y-4">
            <div className="flex flex-wrap items-center gap-x-4 gap-y-1 text-muted">
              <span className="font-mono text-xs">
                {descriptor.name} · <code>{descriptor.network?.id}</code>
              </span>
              <span>Default mode: <strong className="text-ink">{descriptor.safety?.defaultMode || 'dry-run'}</strong></span>
              <span>Spec: <code className="text-xs">{descriptor.spec}</code></span>
            </div>
            <div className="grid md:grid-cols-3 gap-3">
              {[manager, ...specialists]
                .filter(Boolean)
                .map((a) => (
                  <div key={a.id} className="card-flat">
                    <p className="eyebrow">{a.type === 'manager' ? 'Manager' : 'Specialist'}</p>
                    <p className="font-semibold text-ink mt-1">{a.name}</p>
                    <p className="text-muted mt-1">{a.description}</p>
                    <div className="flex flex-wrap gap-1 mt-2">
                      {(a.capabilities || []).map((c) => (
                        <Badge key={c} tone="accent">{c}</Badge>
                      ))}
                    </div>
                    {a.invocation?.endpoint && (
                      <p className="mt-2 text-2xs font-mono text-muted break-all">
                        {a.invocation.method ? `${a.invocation.method} ` : ''}{a.invocation.endpoint}
                      </p>
                    )}
                  </div>
                ))}
            </div>
            <p className="text-xs text-muted">
              Machine-readable copy at <code className="font-mono">/agent-network.json</code>; plan data served from{' '}
              <code className="font-mono">{WORKER_URL}/api/plan</code>.
            </p>
          </div>
        ) : (
          <p className="mt-3 text-muted">Descriptor unavailable right now.</p>
        )}
      </details>
    </div>
  );
}

function captainOf(lineup, player) {
  return lineup.captain?.player.id === player.id;
}

function posCodeOf(player) {
  const t = elementTypeOf(player);
  return { 1: 'GK', 2: 'DEF', 3: 'MID', 4: 'FWD' }[t] || '—';
}
