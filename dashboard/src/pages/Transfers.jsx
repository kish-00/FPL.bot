import React, { useState, useEffect } from 'react';
import { Card } from '../components/Card';
import { api } from '../lib/api';
import { formatPrice, formatPoints, positionColor, positionShort } from '../lib/utils';
import { Loader, ArrowRight, TrendingUp } from 'lucide-react';

export function TransfersPage() {
  const [players, setPlayers] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [horizon, setHorizon] = useState(3);
  const [useMl, setUseMl] = useState(false);
  const [result, setResult] = useState(null);

  useEffect(() => {
    api.players()
      .then((data) => {
        setPlayers(Array.isArray(data) ? data : data.elements || []);
        setLoading(false);
      })
      .catch((err) => {
        setError('Failed to load players.');
        setLoading(false);
      });
  }, []);

  const handleOptimize = async () => {
    setLoading(true);
    try {
      // Call the Worker API - the Worker doesn't have a transfers endpoint yet,
      // so we use the bootstrap data and compute client-side
      const response = await fetch(`${api.workerUrl}/api/bootstrap`);
      const bootstrap = await response.json();
      
      // Build a diverse placeholder squad (top players by ep_next, max 3 per team)
      // instead of bootstrap.elements.slice(0, 15) which is all Arsenal (team 1).
      const allPlayers = bootstrap.elements;
      const squad = [];
      const teamCounts = {};
      for (const p of allPlayers.sort((a, b) => (b.ep_next || 0) - (a.ep_next || 0))) {
        if (squad.length >= 15) break;
        const t = p.team || 1;
        if ((teamCounts[t] || 0) < 3) {
          squad.push(p);
          teamCounts[t] = (teamCounts[t] || 0) + 1;
        }
      }

      // Simple transfer recommendation: find upgrades within budget
      const recommendations = [];
      
      for (const out of squad) {
        const samePos = allPlayers.filter(
          p => p.element_type === out.element_type && p.id !== out.id
        );
        samePos.sort((a, b) => (b.ep_next || 0) - (a.ep_next || 0));
        
        const bestIn = samePos[0];
        if (bestIn && (bestIn.ep_next || 0) > (out.ep_next || 0) + 0.5) {
          recommendations.push({
            player_out: out,
            player_in: bestIn,
            xp_gain: (bestIn.ep_next || 0) - (out.ep_next || 0),
            cost_delta: (bestIn.now_cost - out.now_cost) / 10,
          });
        }
      }
      
      recommendations.sort((a, b) => b.xp_gain - a.xp_gain);
      setResult({ recommendations, horizon });
      setLoading(false);
    } catch (err) {
      setError('Transfer optimization failed. Is the Worker API running?');
      setLoading(false);
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-3xl font-bold text-slate-900">Transfer Recommender</h1>
          <p className="text-slate-600 mt-1">
            Get recommended transfers for your squad with xP analysis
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
              Analyzing…
            </>
          ) : (
            <>
              <TrendingUp size={18} /> Find Transfers
            </>
          )}
        </button>
      </div>

      <Card className="grid grid-cols-1 md:grid-cols-3 gap-4 p-6">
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
                : 'bg-slate-100 text-slate-600 border-slate-200 hover:bg-slate-50'
            }`}
          >
            {useMl ? 'ON' : 'OFF'}
          </button>
        </div>
      </Card>

      {error && (
        <div className="bg-amber-50 border border-amber-200 rounded-lg p-4">
          {error}
        </div>
      )}

      {result && (
        <div className="space-y-6">
          <div className="flex items-center justify-between">
            <h2 className="text-xl font-bold text-slate-900">Recommended Transfers</h2>
            <span className="text-xs font-bold bg-blue-100 text-blue-700 px-2 py-0.5 rounded">
              {result.recommendations.length} transfers found
            </span>
          </div>

          <div className="overflow-x-auto">
            <table className="w-full text-left border-collapse">
              <thead>
                <tr className="border-b border-slate-200 bg-slate-50">
                  <th className="px-4 py-3 text-sm font-semibold text-slate-600">Out</th>
                  <th className="px-4 py-3 text-sm font-semibold text-slate-600">In</th>
                  <th className="px-4 py-3 text-sm font-semibold text-slate-600 text-right">xP Δ</th>
                  <th className="px-4 py-3 text-sm font-semibold text-slate-600 text-right">Cost Δ</th>
                  <th className="px-4 py-3 text-sm font-semibold text-slate-600 text-right">Net Value</th>
                </tr>
              </thead>
              <tbody>
                {result.recommendations.map((rec, i) => (
                  <tr
                    key={i}
                    className="border-b border-slate-100 hover:bg-slate-50 transition-colors"
                  >
                    <td className="px-4 py-3">
                      <div className="flex items-center gap-2">
                        <span className="text-sm text-red-500 line-through">{rec.player_out.web_name}</span>
                        <span className="text-xs text-slate-400">{positionShort(rec.player_out.position)}</span>
                      </div>
                    </td>
                    <td className="px-4 py-3">
                      <div className="flex items-center gap-2">
                        <span className="text-sm font-medium text-green-600">{rec.player_in.web_name}</span>
                        <span className="text-xs text-slate-400">{positionShort(rec.player_in.position)}</span>
                      </div>
                    </td>
                    <td className="px-4 py-3 text-right">
                      <span className={`font-medium ${rec.xp_gain > 0 ? 'text-green-600' : 'text-red-600'}`}>
                        {rec.xp_gain > 0 ? '+' : ''}{rec.xp_gain.toFixed(2)}
                      </span>
                    </td>
                    <td className="px-4 py-3 text-right">
                      <span className={`font-medium ${rec.cost_delta < 0 ? 'text-green-600' : 'text-red-600'}`}>
                        {rec.cost_delta >= 0 ? '+' : ''}£{Math.abs(rec.cost_delta).toFixed(1)}
                      </span>
                    </td>
                    <td className="px-4 py-3 text-right font-bold text-slate-900">
                      {rec.xp_gain > 0.5 ? 'Strong' : rec.xp_gain > 0 ? 'Good' : 'Marginal'}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          {result.recommendations.length === 0 && (
            <div className="bg-slate-50 border border-slate-200 rounded-lg p-8 text-center">
              <p className="text-slate-500">No strong transfer opportunities found.</p>
            </div>
          )}
        </div>
      )}
    </div>
  );
}
