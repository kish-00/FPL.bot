import React, { useEffect, useMemo, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { api, WORKER_URL } from '../lib/api';
import { useBootstrap, nextEvent, formatPoints } from '../lib/fpl';
import { Alert, Badge, EmptyState, PageHeader, Section, Skeleton, Stat } from '../components/ui';
import { Bot, CalendarClock, ShieldCheck } from 'lucide-react';

const CHIP_LABEL = { Wildcard: 'Wildcard', 'Free Hit': 'Free Hit', 'Bench Boost': 'Bench Boost', 'Triple Captain': 'Triple Captain' };

export function AgentPage() {
  const navigate = useNavigate();
  const { data: bootstrap } = useBootstrap();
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

  const agents = descriptor?.agents || [];
  const manager = agents.find((a) => a.type === 'manager');
  const specialists = agents.filter((a) => a.type === 'specialist');

  const chipLabel = plan?.chip?.chip ? CHIP_LABEL[plan.chip.chip] || plan.chip.chip : plan ? 'Hold' : '—';

  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow="Weekly Plan"
        title="The gameweek plan"
        subtitle="Chip timing, transfers and captaincy computed by the FPL.bot agent — published with the reasoning behind each call. Recommendations only; nothing is ever changed on your FPL account."
      >
        {plannedEvent && (
          <Badge tone="neutral" className="px-3 py-1.5 text-xs">
            <CalendarClock size={14} aria-hidden="true" /> Next deadline: GW {plannedEvent.id}
          </Badge>
        )}
      </PageHeader>

      {planState === 'loading' && (
        <div className="grid grid-cols-2 lg:grid-cols-5 gap-3">
          {[0, 1, 2, 3, 4].map((i) => (
            <Skeleton key={i} className="h-24" />
          ))}
        </div>
      )}

      {planState === 'missing' && (
        <EmptyState icon={Bot} title="No plan has been published yet">
          The agent publishes a fresh plan each gameweek once its owner has run it for their entry. Check back nearer the
          deadline, or{' '}
          <button type="button" className="underline font-semibold text-accent" onClick={() => navigate('/#lookup')}>
            explore your own squad
          </button>
          .
        </EmptyState>
      )}

      {planState === 'error' && (
        <Alert tone="danger" title="Couldn’t load the published plan">
          {planError} — <button type="button" className="underline font-semibold" onClick={() => window.location.reload()}>retry</button>
        </Alert>
      )}

      {planState === 'ready' && plan && (
        <>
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
            <Section title="Transfers" subtitle={plan.transfers?.length ? 'Out → in, with the cost difference' : 'The agent recommends holding this week'} flush={Boolean(plan.transfers?.length)}>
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

          <details className="card-flat text-sm">
            <summary className="font-semibold text-ink cursor-pointer">Running this plan for your own entry</summary>
            <p className="mt-3 text-muted">
              The dashboard reads published plans; the solver itself runs locally so your entry never leaves your machine
              beyond public FPL reads. With the CLI installed, run{' '}
              <code className="font-mono text-xs bg-neutral-soft px-1 rounded">fplbot agent plan --entry-id &lt;ID&gt;</code> for a dry
              run, and publish with <code className="font-mono text-xs bg-neutral-soft px-1 rounded">--confirm</code> once{' '}
              <code className="font-mono text-xs bg-neutral-soft px-1 rounded">FPLBOT_PUBLISH_URL</code> and{' '}
              <code className="font-mono text-xs bg-neutral-soft px-1 rounded">FPLBOT_API_TOKEN</code> are set.
            </p>
          </details>
        </>
      )}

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
