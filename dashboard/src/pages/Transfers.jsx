import React, { useState, useEffect } from 'react';
import { Card } from '../components/Card';
import { api } from '../lib/api';
import { formatPrice, formatPoints, positionColor, positionShort } from '../lib/utils';
import { Loader, ArrowRight, TrendingUp, Bot } from 'lucide-react';

export function TransfersPage() {
  const [players, setPlayers] = useState([]);
  const [entry, setEntry] = useState(null);
  const [entryId, setEntryId] = useState(null);
  const [loading, setLoading] = useState(true);
  const [entryLoading, setEntryLoading] = useState(true);
  const [optimizing, setOptimizing] = useState(false);
  const [error, setError] = useState(null);
  const [result, setResult] = useState(null);

  // ── Load all players once (2MB bootstrap) ─────────────────────────
  useEffect(() => {
    api.players()
      .then((data) => {
        setPlayers(Array.isArray(data) ? data : data.elements || []);
        setLoading(false);
      })
      .catch((err) => {
        setError('Failed to load player data.');
        setLoading(false);
      });
  }, []);

  // ── Resolve entry ID: URL param ?entry= or localStorage (set by Entry page) ──
  useEffect(() => {
    const stored = typeof window !== 'undefined'
      ? window.localStorage.getItem('fplbot:lastEntryId')
      : null;
    const urlParams = new URLSearchParams(typeof window !== 'undefined' ? window.location.search : '');
    const fromUrl = urlParams.get('entry');
    const id = fromUrl ? parseInt(fromUrl, 10) : stored ? parseInt(stored, 10) : null;
    if (id) setEntryId(id);
  }, []);

  // ── Fetch the real squad for the entry (public endpoint, no auth) ──
  useEffect(() => {
    if (!entryId) return;
    setEntryLoading(true);
    api.entry(entryId)
      .then((data) => {
        setEntry(data);
        setEntryLoading(false);
      })
      .catch((err) => {
        setError(err.message);
        setEntryLoading(false);
      });
  }, [entryId]);

  const squadIds = entry?.picks?.map((p) => p.element) || [];
  const squadPlayers = players.filter((p) => squadIds.includes(p.id));

  const handleOptimize = async () => {
    if (!entryId) {
      setError('Look up an entry first (Home → Look Up an Entry).');
      return;
    }
    setOptimizing(true);
    try {
      // Build transfer recommendations from the real squad using already-loaded
      // player data — no second bootstrap fetch.
      const HIT_COST = 4;
      // Only surface transfers with positive net value — a paid transfer must
      // earn back more than the 4pt hit to be worth recommending.
      const MIN_NET_GAIN = 0;
      let remainingBank = entry?.bank ?? 0;
      const freeTransfers = entry?.free_transfers ?? 0;
      const usedInIds = new Set();
      const candidates = [];

      // Candidate 1: for each outgoing player, the best affordable same-position
      // replacement that adds meaningful expected points.
      for (const out of squadPlayers) {
        const samePos = players.filter(
          (p) => p.element_type === out.element_type && p.id !== out.id && !squadIds.includes(p.id)
        );
        samePos.sort((a, b) => (b.ep_next || 0) - (a.ep_next || 0));

        let bestIn = null;
        let bestInCostDelta = 0;
        for (const candidate of samePos) {
          const costDelta = (candidate.now_cost - out.now_cost) / 10;
          if (costDelta > remainingBank) continue; // not affordable, try next
          bestIn = candidate;
          bestInCostDelta = costDelta;
          break;
        }
        if (!bestIn) continue;

        const xpGain = (bestIn.ep_next || 0) - (out.ep_next || 0);
        if (xpGain <= 0.5) continue;

        candidates.push({
          player_out: out,
          player_in: bestIn,
          xp_gain: xpGain,
          cost_delta: bestInCostDelta,
        });
      }

      // Candidate 2: allocate free transfers to the highest-xP moves first, then
      // charge -4pt hits for the rest. Keep only moves that clear the hit cost.
      candidates.sort((a, b) => b.xp_gain - a.xp_gain);
      let transfersUsed = 0;
      const recommendations = [];
      for (const c of candidates) {
        if (usedInIds.has(c.player_in.id)) continue; // each replacement used once
        // Aggregate re-check: a move that was affordable against the opening
        // bank may no longer be affordable after earlier recommendations
        // deducted from remainingBank (e.g. £1.0m bank + two +£0.8m moves).
        if (c.cost_delta > remainingBank) continue;
        const willHit = transfersUsed >= freeTransfers;
        const netGain = c.xp_gain - (willHit ? HIT_COST : 0);
        if (netGain <= MIN_NET_GAIN) continue;
        transfersUsed += 1;
        remainingBank -= c.cost_delta;
        usedInIds.add(c.player_in.id);
        recommendations.push({ ...c, hit: willHit, net_gain: netGain });
      }

      // Rank by net value (xP gained minus any hit cost), not raw xP.
      recommendations.sort((a, b) => b.net_gain - a.net_gain);

      const hitRecommendations = recommendations.filter((r) => r.hit);
      const totalHitCost = hitRecommendations.length * HIT_COST;
      const totalNetGain = recommendations.reduce((sum, r) => sum + r.net_gain, 0);

      setResult({
        recommendations,
        squad: squadPlayers,
        totalHitCost,
        totalNetGain,
      });
    } catch (err) {
      setError('Transfer optimization failed.');
    } finally {
      setOptimizing(false);
    }
  };

  if (loading) {
    return (
      <div className="flex justify-center py-20">
        <Loader className="w-8 h-8 animate-spin" />
      </div>
    );
  }

  // No entry resolved yet — prompt the user to look one up.
  if (!entryId) {
    return (
      <div className="space-y-6">
        <div className="flex items-center justify-between">
          <div>
            <h1 className="text-3xl font-bold text-slate-900">Transfer Recommender</h1>
            <p className="text-slate-600 mt-1">
              Get recommended transfers for your squad with xP analysis
            </p>
          </div>
          <Bot size={24} className="text-accent" />
        </div>
        <div className="bg-amber-50 border border-amber-200 rounded-xl p-6">
          <h3 className="text-sm font-bold text-amber-900 mb-2">Look up an entry first</h3>
          <p className="text-amber-800 text-sm mb-4">
            Transfer recommendations are personal to your squad. Go to the home page, look up your
            FPL entry ID, then return here. Your entry ID will be remembered via localStorage.
          </p>
          <button
            onClick={() => {
              const id = document.getElementById('transfer-entry-id');
              if (id?.value) {
                window.localStorage.setItem('fplbot:lastEntryId', id.value);
                window.location.reload();
              }
            }}
            className="btn-primary px-4 py-2"
          >
            Set Entry ID
          </button>
          <input
            id="transfer-entry-id"
            type="number"
            placeholder="Entry ID (e.g. 123456)"
            className="mt-2 px-3 py-2 border border-border rounded-xl text-sm focus:outline-none focus:ring-2 focus:ring-accent"
          />
        </div>
      </div>
    );
  }

  if (entryLoading) {
    return (
      <div className="flex justify-center py-20">
        <Loader className="w-8 h-8 animate-spin" />
      </div>
    );
  }

  if (error) {
    return (
      <div className="bg-amber-50 border border-amber-200 rounded-xl p-6">
        <h3 className="text-sm font-bold text-amber-900 mb-2">Entry not found</h3>
        <p className="text-amber-800 text-sm">{error}</p>
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-3xl font-bold text-slate-900">Transfer Recommender</h1>
          <p className="text-slate-600 mt-1">
            Real squad for entry #{entryId} — {entry.player_name}
            {entry.bank != null && entry.free_transfers != null ? (
              <span className="text-xs text-muted ml-2">
                (£{entry.bank.toFixed(1)}m bank · {entry.free_transfers} free transfer{entry.free_transfers !== 1 ? 's' : ''})
              </span>
            ) : null}
          </p>
        </div>
        <button
          onClick={handleOptimize}
          disabled={optimizing || !squadPlayers.length}
          className="btn-primary"
        >
          {optimizing ? (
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

      {/* ── Your squad ────────────────────────────────────────────── */}
      <Card className="p-6">
        <h3 className="text-lg font-bold text-slate-900 mb-4 flex items-center gap-2">
          <ArrowRight size={16} className="text-accent" />
          Your Squad ({squadPlayers.length} players)
        </h3>
        {squadPlayers.length > 0 ? (
          <div className="overflow-x-auto">
            <table className="w-full text-left border-collapse">
              <thead>
                <tr className="border-b border-slate-200 bg-slate-50">
                  <th className="px-4 py-3 text-sm font-semibold text-slate-600">Player</th>
                  <th className="px-4 py-3 text-sm font-semibold text-slate-600">Position</th>
                  <th className="px-4 py-3 text-sm font-semibold text-slate-600 text-right">Price</th>
                  <th className="px-4 py-3 text-sm font-semibold text-slate-600 text-right">Form</th>
                  <th className="px-4 py-3 text-sm font-semibold text-slate-600 text-right">xP</th>
                </tr>
              </thead>
              <tbody>
                {squadPlayers.map((p) => (
                  <tr
                    key={p.id}
                    className="border-b border-slate-100 hover:bg-slate-50 transition-colors"
                  >
                    <td className="px-4 py-3">
                      <span className={`${positionColor(p.position)} font-medium`}>
                        {p.web_name}
                      </span>
                    </td>
                    <td className="px-4 py-3">
                      <span className="text-xs font-medium text-slate-600">
                        {positionShort(p.position)}
                      </span>
                    </td>
                    <td className="px-4 py-3 text-right text-slate-600">
                      {formatPrice(p.now_cost)}
                    </td>
                    <td className="px-4 py-3 text-right text-slate-600">
                      {formatPoints(p.form)}
                    </td>
                    <td className="px-4 py-3 text-right text-slate-600">
                      {formatPoints(p.ep_next)}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        ) : (
          <p className="text-slate-500 text-center py-8">No squad data available.</p>
        )}
      </Card>

      {error && (
        <div className="bg-amber-50 border border-amber-200 rounded-lg p-4">{error}</div>
      )}

      {result && (
        <div className="space-y-6">
          <div className="flex items-center justify-between">
            <h2 className="text-xl font-bold text-slate-900">Recommended Transfers</h2>
            <span className="text-xs font-bold bg-blue-100 text-blue-700 px-2 py-0.5 rounded">
              {result.recommendations.length} transfers found
            </span>
          </div>

          {result.recommendations.length > 0 && (
            <div
              className={`rounded-lg border p-3 text-sm ${
                result.totalHitCost > 0
                  ? "bg-amber-50 border-amber-200 text-amber-800"
                  : "bg-blue-50 border-blue-200 text-blue-800"
              }`}
            >
              {result.recommendations.length} transfer(s);{" "}
              {result.totalHitCost > 0 ? `−${result.totalHitCost}pt hit` : "no hit"};{" "}
              +{result.totalNetGain.toFixed(1)} net EP next GW
            </div>
          )}

          <div className="overflow-x-auto">
            <table className="w-full text-left border-collapse">
              <thead>
                <tr className="border-b border-slate-200 bg-slate-50">
                  <th className="px-4 py-3 text-sm font-semibold text-slate-600">Out</th>
                  <th className="px-4 py-3 text-sm font-semibold text-slate-600">In</th>
                  <th className="px-4 py-3 text-sm font-semibold text-slate-600 text-right">xP Δ</th>
                  <th className="px-4 py-3 text-sm font-semibold text-slate-600 text-right">Cost Δ</th>
                  <th className="px-4 py-3 text-sm font-semibold text-slate-600 text-right">Hit</th>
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
                        <span className="text-sm text-red-500 line-through">
                          {rec.player_out.web_name}
                        </span>
                        <span className="text-xs text-slate-400">
                          {positionShort(rec.player_out.position)}
                        </span>
                      </div>
                    </td>
                    <td className="px-4 py-3">
                      <div className="flex items-center gap-2">
                        <span className="text-sm font-medium text-green-600">
                          {rec.player_in.web_name}
                        </span>
                        <span className="text-xs text-slate-400">
                          {positionShort(rec.player_in.position)}
                        </span>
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
                    <td className="px-4 py-3 text-right">
                      <span
                        className={`font-medium text-xs ${rec.hit ? 'text-orange-600' : 'text-green-600'}`}
                      >
                        {rec.hit ? '-4' : '0'}
                      </span>
                    </td>
                    <td className="px-4 py-3 text-right font-bold text-slate-900">
                      {rec.net_gain.toFixed(1)}
                      <br />
                      <span className="text-xs text-slate-500 font-normal">
                        {rec.net_gain >= 2 ? 'Strong' : 'Good'}
                      </span>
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
