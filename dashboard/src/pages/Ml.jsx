import React, { useState, useEffect } from 'react';
import { Card } from '../components/Card';
import { api } from '../lib/api';
import { TrendingUp, Loader } from 'lucide-react';

export function MlPage() {
  const [predictions, setPredictions] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [minXp, setMinXp] = useState(0);

  useEffect(() => {
    api.players()
      .then(async (data) => {
        const players = Array.isArray(data) ? data : data.elements || [];
        try {
          const resp = await fetch(
            `${api.WORKER_URL.replace('/api', '')}/ml-predict?min_xp=${minXp}`,
          );
          if (resp.ok) {
            const mlData = await resp.json();
            setPredictions(mlData.players || []);
          } else {
            setError('ML predictions not available. Train models first via CLI.');
          }
        } catch (err) {
          setError('ML endpoint not available on Worker.');
        } finally {
          setLoading(false);
        }
      })
      .catch(() => {
        setError('Failed to load players.');
        setLoading(false);
      });
  }, [minXp, api.WORKER_URL]);

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-3xl font-bold text-slate-900">ML Predictions</h1>
          <p className="text-slate-600 mt-1">
            Machine Learning expected points vs FPL's official ep_next
          </p>
        </div>
      </div>

      {error && (
        <div className="bg-amber-50 border border-amber-200 rounded-lg p-4">
          <h3 className="text-sm font-bold text-amber-800 mb-2">ML Not Available</h3>
          <p className="text-sm text-amber-700">
            {error}. Train models with: <code className="bg-amber-100 px-2 py-0.5 rounded text-amber-800">fplbot train-ml</code>
          </p>
        </div>
      )}

      <div className="flex gap-4 mb-6">
        <div className="flex items-center gap-2">
          <label className="text-sm font-medium text-slate-700">Min ML xP:</label>
          <input
            type="number"
            value={minXp}
            step="0.1"
            onChange={(e) => setMinXp(parseFloat(e.target.value) || 0)}
            className="input-field w-24"
          />
        </div>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-3 gap-6 mb-6">
        <Card className="p-4">
          <h3 className="text-sm font-medium text-slate-500 uppercase tracking-wider">Players Analyzed</h3>
          <p className="text-2xl font-bold text-slate-900">{predictions.length}</p>
        </Card>
        <Card className="p-4">
          <h3 className="text-sm font-medium text-slate-500 uppercase tracking-wider">Avg ML xP</h3>
          <p className="text-2xl font-bold text-slate-900">
            {predictions.length > 0
              ? (
                predictions.reduce((sum, p) => sum + (p.ml_xp || 0), 0) /
                predictions.length
              ).toFixed(2)
              : '—'
              }
          </p>
        </Card>
        <Card className="p-4">
          <h3 className="text-sm font-medium text-slate-500 uppercase tracking-wider">Top ML Pick</h3>
          <p className="text-2xl font-bold text-blue-600">
            {predictions.length > 0 ? predictions[0]?.web_name || '—' : '—'}
          </p>
        </Card>
      </div>

      {loading ? (
        <div className="flex justify-center py-20">
          <Loader className="w-8 h-8 animate-spin text-blue-600" />
        </div>
      ) : (
        <div className="overflow-x-auto">
          <table className="w-full text-left border-collapse">
            <thead>
              <tr className="border-b border-slate-200 bg-slate-50">
                <th className="px-4 py-3 text-sm font-semibold text-slate-600">Player</th>
                <th className="px-4 py-3 text-sm font-semibold text-slate-600">Pos</th>
                <th className="px-4 py-3 text-sm font-semibold text-slate-600">Team</th>
                <th className="px-4 py-3 text-sm font-semibold text-slate-600 text-right">Price</th>
                <th className="px-4 py-3 text-sm font-semibold text-slate-600 text-right">FPL xP</th>
                <th className="px-4 py-3 text-sm font-semibold text-slate-600 text-right">ML xP</th>
                <th className="px-4 py-3 text-sm font-semibold text-slate-600 text-right">Diff</th>
              </tr>
            </thead>
            <tbody>
              {predictions.slice(0, 30).map((p) => {
                const diff = (p.ml_xp || 0) - (p.ep_next || 0);
                return (
                  <tr
                    key={p.id}
                    className="border-b border-slate-100 hover:bg-slate-50 transition-colors"
                  >
                    <td className="px-4 py-3">
                      <div className="font-medium text-slate-900">{p.web_name}</div>
                    </td>
                    <td className="px-4 py-3">
                      <span
                        className={`text-xs font-bold px-2 py-0.5 rounded ${
                          p.position === 'GK'
                            ? 'text-blue-600 bg-blue-100'
                            : p.position === 'DEF'
                            ? 'text-green-600 bg-green-100'
                            : p.position === 'MID'
                            ? 'text-purple-600 bg-purple-100'
                            : 'text-red-600 bg-red-100'
                        }`}
                      >
                        {p.position}
                      </span>
                    </td>
                    <td className="px-4 py-3 text-slate-600">{p.team_name}</td>
                    <td className="px-4 py-3 text-right font-medium text-slate-900">
                      £{(p.price || p.now_cost / 10).toFixed(1)}
                    </td>
                    <td className="px-4 py-3 text-right text-slate-600">
                      {(p.ep_next || 0).toFixed(2)}
                    </td>
                    <td className="px-4 py-3 text-right font-medium text-blue-600">
                      {(p.ml_xp || 0).toFixed(2)}
                    </td>
                    <td className="px-4 py-3 text-right">
                      <span
                        className={`text-xs font-medium ${
                          diff > 0 ? 'text-green-600' : diff < 0 ? 'text-red-600' : 'text-slate-600'
                        }`}
                      >
                        {diff >= 0 ? '+' : ''}{diff.toFixed(2)}
                      </span>
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}
