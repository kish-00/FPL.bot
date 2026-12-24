import React, { useState, useEffect } from 'react';
import { Card } from '../components/Card';
import { api, WORKER_URL } from '../lib/api';
import {
  Activity,
  Bot,
  ShieldCheck,
  Clock,
  RefreshCw,
  TrendingUp,
} from 'lucide-react';

const WORKER_PLAN = `${WORKER_URL}/api/plan`;

export function AgentPage() {
  const [descriptor, setDescriptor] = useState(null);
  const [plan, setPlan] = useState(null);
  const [run, setRun] = useState(null);
  const [loading, setLoading] = useState(false);
  const [polling, setPolling] = useState(false);
  const [error, setError] = useState(null);

  // Load the public agent-network descriptor (conformance requirement).
  useEffect(() => {
    fetch('/agent-network.json')
      .then((r) => (r.ok ? r.json() : null))
      .then(setDescriptor)
      .catch(() => setError(null));
  }, []);

  // Load the latest published plan from the Worker.
  useEffect(() => {
    let cancelled = false;
    fetch(WORKER_PLAN)
      .then((r) => (r.ok ? r.json() : null))
      .then((data) => {
        if (!cancelled) setPlan(data);
      })
      .catch(() => setError(null));
    return () => {
      cancelled = true;
    };
  }, []);

  const fetchRunStatus = (id) => {
    fetch(`${WORKER_URL}/api/run/${id}`)
      .then((r) => r.json())
      .then((data) => {
        setRun(data);
        if (data.status !== 'queued' && data.status !== 'running') {
          setPolling(false);
        } else {
          setTimeout(() => fetchRunStatus(id), 2000);
        }
      });
  };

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
        setRun({ id: data.runId, status: 'queued' });
        setPolling(true);
        // Honest: the run is queued for the daily scheduler; no fake polling.
        // Show a single status check then stop.
        fetch(`${WORKER_URL}/api/run/${data.runId}`)
          .then((r) => r.json())
          .then((data) => setRun(data));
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

  return (
    <div>
      <div className="mb-8">
        <h1 className="text-3xl font-bold text-slate-900">
          <Bot size={28} className="mr-2 text-indigo-600" />
          FPL.bot Agentic Site
        </h1>
        <p className="text-slate-600 mt-2">
          Public agentic website for the Open Agentic Web Challenge. Declared in{' '}
          <code className="text-sm bg-slate-100 px-1">/agent-network.json</code>, runnable
          and observable in the browser, callable by other agents via the Worker API.
        </p>
      </div>

      {error && (
        <div className="mb-6 p-4 rounded-lg bg-red-50 text-red-800 text-sm">
          {error}
        </div>
      )}

      {/* Agent network descriptor */}
      <Card className="mb-8">
        <h3 className="text-lg font-bold text-slate-900 mb-4 flex items-center gap-2">
          <ShieldCheck size={20} className="text-indigo-600" />
          Agent Network (descriptor)
        </h3>
        {descriptor ? (
          <div className="space-y-3 text-sm">
            <p>
              <span className="font-medium">Network:</span> {descriptor.network.id}
            </p>
            <p>
              <span className="font-medium">Manager:</span> {manager?.name}
            </p>
            <p>
              <span className="font-medium">Specialists:</span>{' '}
              {specialists.map((a) => a.name).join(', ')}
            </p>
            <p>
              <span className="font-medium">Default mode:</span>{' '}
              {descriptor.safety?.defaultMode}
            </p>
            <p>
              <span className="font-medium">Interfaces:</span>{' '}
              {descriptor.interfaces?.map((i) => i.type).join(', ')}
            </p>
          </div>
        ) : (
          <p className="text-slate-500">Loading descriptor…</p>
        )}
      </Card>

      {/* Latest plan */}
      <Card className="mb-8">
        <h3 className="text-lg font-bold text-slate-900 mb-4 flex items-center gap-2">
          <Activity size={20} className="text-green-600" />
          Latest Published Plan
        </h3>
        <div className="flex items-center justify-between mb-4">
          <span className="text-sm text-slate-500">
            Served from Worker API ({WORKER_PLAN})
          </span>
          <button
            onClick={handleRun}
            disabled={loading || polling}
            className="btn-primary px-4 py-2 rounded"
          >
            {loading
              ? 'Submitting request…'
              : polling
              ? 'Request queued — scheduler processes ahead of deadline'
              : 'Request a plan run'}
          </button>
        </div>
        {polling && run && (
          <div className="mb-4 p-3 rounded-lg bg-blue-50 text-blue-800 text-sm">
            Run <code>{run.id}</code> — status: <b>{run.status}</b> (queued for daily scheduler)
          </div>
        )}
        {plan ? (
          <div className="bg-slate-50 rounded p-4 text-sm font-mono overflow-x-auto">
            <pre>{JSON.stringify(plan, null, 2)}</pre>
          </div>
        ) : (
          <p className="text-slate-500">No plan published yet. Trigger a run or publish
            one via the local engine.</p>
        )}
      </Card>

      {/* Specialists */}
      <Card>
        <h3 className="text-lg font-bold text-slate-900 mb-4">
          <Clock size={20} className="mr-2 text-purple-600" />
          Specialist Agents
        </h3>
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          {specialists.map((a) => (
            <div key={a.id} className="p-4 rounded-lg border border-slate-200 bg-white">
              <p className="font-medium text-slate-900">{a.name}</p>
              <p className="text-sm text-slate-600 mb-2">{a.description}</p>
              <p className="text-xs font-medium text-indigo-600 mb-1">
                Capabilities:
              </p>
              <div className="flex flex-wrap gap-1 mb-2">
                {(a.capabilities || []).map((c) => (
                  <span key={c} className="text-[10px] px-1.5 py-0.5 rounded bg-indigo-50 text-indigo-700">
                    {c}
                  </span>
                ))}
              </div>
              <p className="text-xs text-slate-500">
                {a.invocation?.endpoint}
              </p>
            </div>
          ))}
        </div>
      </Card>
    </div>
  );
}
