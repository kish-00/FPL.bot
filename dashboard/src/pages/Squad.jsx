import React, { useState, useEffect, useCallback } from 'react';
import { Card } from '../components/Card';
import { api } from '../lib/api';
import { formatPrice, formatPoints, positionColor, positionShort } from '../lib/utils';
import { Loader, Play, RefreshCcw, ShieldCheck } from 'lucide-react';

export function SquadPage() {
  const [budget, setBudget] = useState(100);
  const [horizon, setHorizon] = useState(3);
  const [useMl, setUseMl] = useState(false);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);
  const [result, setResult] = useState(null);

  const handleOptimize = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const response = await fetch(`${api.WORKER_URL.replace('/api', '')}/optimize`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          budget,
          horizon,
          use_ml: useMl,
        }),
      });
      if (!response.ok) {
        throw new Error('Optimization failed');
      }
      const data = await response.json();
      setResult(data);
    } catch (err) {
      // Worker may not have POST endpoint; fall back to local computation message
      setError(
        'Direct Worker optimization not available. Use the CLI: fplbot optimize --horizon ' +
          horizon +
          ' --budget ' +
          budget +
          (useMl ? ' --use-ml' : ''),
      );
    } finally {
      setLoading(false);
    }
  }, [budget, horizon, useMl, api.WORKER_URL]);

  return (
    <div className="space-y-8">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-3xl font-bold text-slate-900">Squad Optimizer</h1>
          <p className="text-slate-600 mt-1">
            Build optimal FPL squads using CBC solver and ML predictions
          </p>
        </div>
        <button
          onClick={handleOptimize}
          disabled={loading}
          className="btn-primary"
        >
          {loading ? (
            <>
              <Loader className="w-4 h-4 animate-spin mr-2" />
              Optimizing…
            </>
          ) : (
            <>
              <Play size={18} /> Optimize Squad
            </>
          )}
        </button>
      </div>

      <Card className="grid grid-cols-1 md:grid-cols-4 gap-4 p-6">
        <div className="flex flex-col gap-2">
          <label className="text-sm font-medium text-slate-700">Budget (£m)</label>
          <input
            type="number"
            value={budget}
            onChange={(e) => setBudget(parseFloat(e.target.value) || 100)}
            min="40"
            max="150"
            step="0.1"
            className="input-field"
          />
        </div>
        <div className="flex flex-col gap-2">
          <label className="text-sm font-medium text-slate-700">Horizon (GW)</label>
          <select
            value={horizon}
            onChange={(e) => setHorizon(parseInt(e.target.value))}
            className="input-field"
          >
            {[1, 2, 3, 4, 5].map((h) => (
              <option key={h} value={h}>
                {h} Gameweek{h > 1 ? 's' : ''}
              </option>
            ))}
          </select>
        </div>
        <div className="flex flex-col gap-2">
          <label className="text-sm font-medium text-slate-700">ML Predictions</label>
          <button
            onClick={() => setUseMl((prev) => !prev)}
            className={`px-3 py-2 rounded-md text-sm font-medium border ${
              useMl
                ? 'bg-blue-50 text-blue-600 border-blue-200'
                : 'bg-slate-100 text-slate-600 border-slate-200 hover:bg-slate-200'
            }`}
          >
            {useMl ? 'ON' : 'OFF'}
          </button>
          <p className="text-xs text-slate-500 mt-1">
            Use ML model instead of FPL ep_next
          </p>
        </div>
        <div className="flex flex-col gap-2">
          <label className="text-sm font-medium text-slate-700">Chips</label>
          <div className="flex gap-2">
            {['wildcard', 'freehit', 'bboost', 'tcaptain'].map((chip) => (
              <button
                key={chip}
                onClick={() => {}}
                className="px-3 py-1 rounded text-xs bg-white border border-slate-300 text-slate-600 hover:bg-slate-50"
              >
                {chip}
              </button>
            ))}
          </div>
        </div>
      </Card>

      {error && (
        <div className="bg-amber-50 border border-amber-200 rounded-lg p-4">
          <h3 className="text-sm font-bold text-amber-800 mb-2">Note</h3>
          <p className="text-sm text-amber-700">
            {error}
          </p>
        </div>
      )}

      {result && (
        <div className="space-y-6">
          <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
            <Card className="p-4">
              <h3 className="text-sm font-medium text-slate-500 uppercase tracking-wider">Total xP</h3>
              <p className="text-3xl font-bold text-blue-600">{result.total_expected_points}</p>
            </Card>
            <Card className="p-4">
              <h3 className="text-sm font-medium text-slate-500 uppercase tracking-wider">Total Cost</h3>
              <p className="text-3xl font-bold text-slate-900">£{result.total_cost?.toFixed(1) || '—'}m</p>
            </Card>
            <Card className="p-4">
              <h3 className="text-sm font-medium text-slate-500 uppercase tracking-wider">Solve Time</h3>
              <p className="text-3xl font-bold text-slate-900">{result.solve_time_seconds}s</p>
            </Card>
          </div>

          {result.chips_used && Object.entries(result.chips_used).length > 0 && (
            <div className="flex gap-2">
              {Object.entries(result.chips_used).map(([chip, count]) => (
                <span
                  key={chip}
                  className="px-3 py-1 rounded-full bg-blue-100 text-blue-700 text-xs font-medium"
                >
                  {chip} ×{count}
                </span>
              ))}
            </div>
          )}

          <div className="space-y-4">
            {result.horizon.map((plan, idx) => (
              <Card key={idx} className="border-blue-200">
                <div className="flex items-center justify-between mb-4">
                  <h3 className="text-lg font-bold text-slate-900">
                    Gameweek {plan.gameweek}
                  </h3>
                  <div className="flex items-center gap-2">
                    <span className="text-xs font-medium bg-slate-100 text-slate-600 px-2 py-1 rounded">
                      Cost: £{plan.total_cost?.toFixed(1) || '—'}m
                    </span>
                    <span className="text-xs font-medium bg-green-100 text-green-700 px-2 py-1 rounded">
                      ITB: £{plan.itb?.toFixed(1) || '—'}m
                    </span>
                    {plan.chip && (
                      <span className="text-xs font-medium bg-blue-100 text-blue-700 px-2 py-1 rounded">
                        Chip: {plan.chip}
                      </span>
                    )}
                  </div>
                </div>

                <div className="grid grid-cols-1 md:grid-cols-2 gap-4 mb-4">
                  <div>
                    <h4 className="text-sm font-medium text-slate-500 mb-2">Starting XI</h4>
                    <div className="space-y-1">
                      {plan.starting_11.map((p) => (
                        <div
                          key={p.id}
                          className="flex items-center justify-between px-3 py-2 bg-slate-50 rounded border border-slate-100"
                        >
                          <div className="flex items-center gap-2">
                            <span className="font-medium text-slate-900">{p.web_name}</span>
                            <span
                              className={`text-xs font-bold px-2 py-0.5 rounded ${positionColor(p.position)}`}
                            >
                              {positionShort(p.position)}
                            </span>
                          </div>
                          <span className="text-xs text-slate-500">
                            {formatPoints(p.ep_next || 0)} xP
                          </span>
                        </div>
                      ))}
                    </div>
                  </div>
                  <div>
                    <h4 className="text-sm font-medium text-slate-500 mb-2">Bench</h4>
                    <div className="space-y-1">
                      {plan.bench.map((p) => (
                        <div
                          key={p.id}
                          className="flex items-center justify-between px-3 py-2 bg-slate-50 rounded border border-slate-100"
                        >
                          <span className="text-sm text-slate-600">{p.web_name}</span>
                          <span className="text-xs text-slate-500">{positionShort(p.position)}</span>
                        </div>
                      ))}
                    </div>
                  </div>
                </div>

                {plan.transfers_in && plan.transfers_in.length > 0 && (
                  <div className="mt-4 pt-4 border-t border-slate-100">
                    <h4 className="text-sm font-medium text-slate-500 mb-2">Transfers</h4>
                    <div className="flex items-center gap-2 text-sm">
                      {plan.transfers_out.map((p) => (
                        <span key={p.id} className="text-red-600 font-medium">
                          − {p.web_name}
                        </span>
                      ))}
                      <span className="text-slate-500">→</span>
                      {plan.transfers_in.map((p) => (
                        <span key={p.id} className="text-green-600 font-medium">
                          + {p.web_name}
                        </span>
                      ))}
                    </div>
                  </div>
                )}
              </Card>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}
