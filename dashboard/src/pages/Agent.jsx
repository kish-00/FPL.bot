import React, { useState, useEffect } from 'react';
import { Card, Skeleton } from '../components/Card';
import { WORKER_URL } from '../lib/api';
import { Activity, Bot, ShieldCheck, Clock, Play, RefreshCcw, AlertTriangle } from 'lucide-react';

const WORKER_PLAN = `${WORKER_URL}/api/plan`;

export function AgentPage() {
  const [descriptor, setDescriptor] = useState(null);
  const [plan, setPlan] = useState(null);
  const [run, setRun] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);

  // Load the public agent-network descriptor (conformance requirement).
  useEffect(() => {
    fetch('/agent-network.json')
      .then((r) => (r.ok ? r.json() : null))
      .then(setDescriptor)
      .catch((err) => setError(`Failed to load agent descriptor: ${err.message}`));
  }, []);

  // Load the latest published plan from the Worker.
  useEffect(() => {
    let cancelled = false;
    fetch(WORKER_PLAN)
      .then((r) => {
        if (!r.ok) {
          if (r.status === 404) {
            return null;
          }
          throw new Error(`Worker returned ${r.status}`);
        }
        return r.json();
      })
      .then((data) => {
        if (!cancelled) setPlan(data);
      })
      .catch((err) => setError(`Failed to load plan: ${err.message}`));
    return () => {
      cancelled = true;
    };
  }, []);

  const handleRun = async () => {
    setLoading(true);
    setError(null);
    try {
      const resp = await fetch(`${WORKER_URL}/api/run`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ source: 'agent-interface' }),
      });
      const data = await resp.json();
      if (data.ok) {
        setRun({ id: data.runId, status: data.status });
      } else {
        setError(data.error || 'Run request failed');
      }
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  };

  const agents = descriptor?.agents || [];
  const manager = agents.find((a) => a.type === 'manager');
  const specialists = agents.filter((a) => a.type === 'specialist');

  function planSummary(plan) {
    if (!plan) return null;
    const gw = plan.gameweek || '—';
    const chip = plan.chip && plan.chip.chip ? plan.chip.chip : plan.chip ? 'hold' : null;
    const captain = plan.captain && plan.captain.player ? plan.captain.player : null;
    const transfers = plan.transfers || [];
    const rationale = plan.rationale_summary || '—';
    return (
      <div className="space-y-3 text-sm">
        <div className="grid grid-cols-1 md:grid-cols-4 gap-3">
          <div className="bg-slate-light rounded-xl p-3">
            <p className="text-xs font-medium text-muted uppercase tracking-wider">Gameweek</p>
            <p className="text-lg font-bold text-ink">{gw}</p>
          </div>
          <div className="bg-slate-light rounded-xl p-3">
            <p className="text-xs font-medium text-muted uppercase tracking-wider">Chip</p>
            <p className="text-lg font-bold text-ink">{chip || 'Hold'}</p>
          </div>
          <div className="bg-slate-light rounded-xl p-3">
            <p className="text-xs font-medium text-muted uppercase tracking-wider">Captain</p>
            <p className="text-lg font-bold text-ink">{captain || 'none'}</p>
          </div>
          <div className="bg-slate-light rounded-xl p-3">
            <p className="text-xs font-medium text-muted uppercase tracking-wider">Transfers</p>
            <p className="text-lg font-bold text-ink">{transfers.length}</p>
          </div>
        </div>
        <div className="bg-white border border-border rounded-xl p-4">
          <p className="text-xs font-medium text-muted uppercase tracking-wider mb-1">Rationale</p>
          <p className="text-sm text-ink">{rationale}</p>
        </div>
      </div>
    );
  }

  return (
    <div>
      <div className="mb-8">
        <h1 className="text-4xl font-display font-bold text-ink flex items-center gap-3">
          <Bot size={32} className="text-accent" />
          FPL.bot Agentic Site
        </h1>
        <p className="text-muted mt-2">
          Public agentic website for the Open Agentic Web Challenge. Declared in{' '}
          <code className="text-sm bg-slate-light px-1.5 py-0.5 rounded">/agent-network.json</code>,
          runnable and observable in the browser, callable by other agents via the Worker API.
        </p>
      </div>

      {error && (
        <div className="mb-6 p-4 rounded-xl bg-amber-50 border border-amber-200 text-amber-800 text-sm">
          {error}
        </div>
      )}

      {/* Agent network descriptor */}
      <Card className="mb-8">
        <h3 className="text-lg font-display font-bold text-ink mb-4 flex items-center gap-2">
          <ShieldCheck size={20} className="text-accent" />
          Agent Network (descriptor)
        </h3>
        {loading ? (
          <div className="space-y-3">
            <Skeleton className="h-4 w-1/3" />
            <Skeleton className="h-4 w-1/2" />
          </div>
        ) : descriptor ? (
          <div className="space-y-6">
            <div className="bg-slate-light rounded-xl p-4">
              <p className="text-xs font-medium text-muted uppercase tracking-wider mb-1">Network</p>
              <p className="text-sm font-semibold text-ink">{descriptor.network?.id}</p>
              <p className="text-sm text-muted mt-1">
                Default mode: {descriptor.safety?.defaultMode}
              </p>
            </div>
            <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
              {manager && (
                <Card className="p-4 border-transparent">
                  <p className="text-xs font-medium text-muted uppercase tracking-wider mb-1">Manager</p>
                  <p className="text-sm font-semibold text-ink">{manager.name}</p>
                  <p className="text-xs text-muted mt-1">{manager.description}</p>
                  <p className="text-xs font-mono text-muted mt-2">
                    {manager.invocation?.endpoint}
                  </p>
                </Card>
              )}
              {specialists.map((a) => (
                <Card key={a.id} className="p-4 border-transparent">
                  <p className="text-xs font-medium text-muted uppercase tracking-wider mb-1">Specialist</p>
                  <p className="text-sm font-semibold text-ink">{a.name}</p>
                  <p className="text-xs text-muted mt-1">{a.description}</p>
                  <div className="flex flex-wrap gap-1 mt-2">
                    {(a.capabilities || []).map((c) => (
                      <span key={c} className="text-[10px] px-2 py-0.5 rounded bg-accent/10 text-accent font-medium">
                        {c}
                      </span>
                    ))}
                  </div>
                  <p className="text-xs font-mono text-muted mt-2">{a.invocation?.endpoint}</p>
                </Card>
              ))}
            </div>
          </div>
        ) : (
          <p className="text-muted">Loading descriptor…</p>
        )}
      </Card>

      {/* Latest plan */}
      <Card className="mb-8">
        <div className="flex items-center justify-between mb-4">
          <div>
            <h3 className="text-lg font-display font-bold text-ink flex items-center gap-2">
              <Activity size={20} className="text-green-600" />
              Latest Published Plan
            </h3>
            <p className="text-xs text-muted">
              Served from Worker API ({WORKER_PLAN})
            </p>
          </div>
          <button
            onClick={handleRun}
            disabled={loading}
            className="btn-primary"
          >
            {loading ? (
              <>
                <RefreshCcw size={16} className="animate-spin mr-2" />
                Queuing…
              </>
            ) : (
              <>
                <Play size={16} className="mr-2" />
                Queue a plan run
              </>
            )}
          </button>
        </div>
        {run && (
          <div className="mb-4 p-3 rounded-xl bg-blue-50 border border-blue-100 text-blue-800 text-sm">
            Run <code className="font-mono">{run.id}</code> — queued (status: {run.status}). The
            scheduled agent publishes a fresh plan ahead of each deadline; refresh to see the latest
            plan.
          </div>
        )}
        {plan ? (
          <>
            {plan.stale || plan.session_available === false ? (
              <div className="mb-4 p-4 rounded-xl bg-amber-50 border border-amber-200 text-amber-800 text-sm flex items-start gap-3">
                <AlertTriangle size={18} className="mt-0.5" />
                <div>
                  <p className="font-medium">Public-data placeholder — not a personalised plan.</p>
                  <p className="text-xs text-amber-700 mt-1">
                    No authenticated FPL session is connected, so the Worker serves a public-data
                    placeholder for GW {plan.gameweek || '—'}{' '}
                    {plan.stale && `(${plan.current_gameweek != null ? `current GW is ${plan.current_gameweek}` : 'stale'})`.trim()}.
                    Log in and publish a plan via
                    <code className="font-mono">fplbot agent plan --entry-id &lt;ID&gt; --confirm</code> to see
                    recommendations for your real squad.
                  </p>
                </div>
              </div>
            ) : null}
            <div>{planSummary(plan)}</div>
          </>
        ) : (
          <p className="text-muted">No plan published yet. Trigger a run or publish one via the local engine.</p>
        )}
      </Card>
    </div>
  );
}
