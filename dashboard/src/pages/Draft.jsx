import React, { useState, useEffect } from 'react';
import { Card } from '../components/Card';
import { api } from '../lib/api';
import { formatPrice, formatPoints, positionColor, positionShort } from '../lib/utils';
import { Loader, Play, User, TrendingUp } from 'lucide-react';

export function DraftPage() {
  const [players, setPlayers] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [totalTeams, setTotalTeams] = useState(10);
  const [myTeam, setMyTeam] = useState(1);
  const [nRounds, setNRounds] = useState(15);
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

  const handleDraft = () => {
    if (!players.length) return;
    
    setLoading(true);
    try {
      // Simple snake draft simulation
      const available = [...players];
      const draftedIds = new Set();
      const teamSquads = {};
      const picks = [];
      
      // Initialize teams
      for (let t = 1; t <= totalTeams; t++) {
        teamSquads[t] = [];
      }
      
      const posCounts = {};
      for (let t = 1; t <= totalTeams; t++) {
        posCounts[t] = { GK: 0, DEF: 0, MID: 0, FWD: 0 };
      }
      
      const rosterSpots = { GK: 2, DEF: 5, MID: 5, FWD: 3 };
      
      // Replacement values
      const replacementValues = {};
      Object.entries(rosterSpots).forEach(([pos, nPerTeam]) => {
        const posEtype = { GK: 1, DEF: 2, MID: 3, FWD: 4 }[pos];
        const posPlayers = available
          .filter(p => p.element_type === posEtype && !draftedIds.has(p.id))
          .sort((a, b) => (b.ep_next || 0) - (a.ep_next || 0));
        const needed = totalTeams * nPerTeam;
        replacementValues[pos] = posPlayers.length > needed 
          ? (posPlayers[needed]?.ep_next || 0)
          : (posPlayers[posPlayers.length - 1]?.ep_next || 0);
      });
      
      for (let round = 1; round <= nRounds; round++) {
        const order = round % 2 === 1 
          ? Array.from({ length: totalTeams }, (_, i) => i + 1)
          : Array.from({ length: totalTeams }, (_, i) => totalTeams - i);
        
        for (const teamId of order) {
          const myTurn = teamId === myTeam;
          
          // Score available players
          let bestPlayer = null;
          let bestScore = -Infinity;
          
          for (const p of available) {
            if (draftedIds.has(p.id)) continue;
            
            const pos = p.position === 'GK' ? 'GK' : p.position === 'DEF' ? 'DEF' : p.position === 'MID' ? 'MID' : 'FWD';
            const ep = p.ep_next || 0;
            const vorp = ep - (replacementValues[pos] || 0);
            
            const posAvailable = available.filter(a => a.position === pos && !draftedIds.has(a.id)).length;
            const scarcity = 1.0 + Math.max(0, (10 - posAvailable)) * 0.05;
            
            let need = 1.0;
            const count = posCounts[teamId][pos];
            if (count >= rosterSpots[pos]) need = 0.1;
            else if (pos === 'GK' && count === 0) need = 1.5;
            else if (pos === 'GK' && count === 1) need = 0.5;
            else if (pos === 'DEF' && count < 3) need = 1.3;
            else if (pos === 'DEF' && count < 5) need = 0.7;
            else if (pos === 'MID' && count < 3) need = 1.3;
            else if (pos === 'MID' && count < 5) need = 0.8;
            else if (pos === 'FWD' && count === 0) need = 1.4;
            else if (pos === 'FWD' && count < 3) need = 0.9;
            
            const score = vorp * scarcity * need;
            
            if (score > bestScore) {
              bestScore = score;
              bestPlayer = p;
            }
          }
          
          if (bestPlayer) {
            draftedIds.add(bestPlayer.id);
            teamSquads[teamId].push(bestPlayer);
            posCounts[teamId][bestPlayer.position]++;

            const replacement = replacementValues[bestPlayer.position] || 0;
            picks.push({
              round,
              pick_in_round: order.indexOf(teamId) + 1,
              team_id: teamId,
              player_id: bestPlayer.id,
              player_name: bestPlayer.web_name,
              position: bestPlayer.position,
              team_name: bestPlayer.team_name,
              price: bestPlayer.now_cost / 10,
              ep_next: bestPlayer.ep_next || 0,
              vorp: (bestPlayer.ep_next || 0) - replacement,
              is_my_pick: teamId === myTeam,
            });
          }
        }
      }
      
      const myPicks = picks.filter(p => p.is_my_pick);
      setResult({ picks, myPicks });
      setLoading(false);
    } catch (err) {
      setError('Draft simulation failed.');
      setLoading(false);
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-3xl font-bold text-slate-900">Draft Optimizer</h1>
          <p className="text-slate-600 mt-1">
            Snake draft simulator with VBD-based pick recommendations
          </p>
        </div>
      </div>

      <Card className="grid grid-cols-1 md:grid-cols-4 gap-4 p-6">
        <div className="flex flex-col gap-2">
          <label className="text-sm font-medium text-slate-700">Teams</label>
          <input
            type="number"
            value={totalTeams}
            onChange={(e) => setTotalTeams(parseInt(e.target.value) || 10)}
            min="2"
            max="20"
            className="input-field"
          />
        </div>
        <div className="flex flex-col gap-2">
          <label className="text-sm font-medium text-slate-700">Your Position</label>
          <input
            type="number"
            value={myTeam}
            onChange={(e) => setMyTeam(parseInt(e.target.value) || 1)}
            min="1"
            max={totalTeams}
            className="input-field"
          />
        </div>
        <div className="flex flex-col gap-2">
          <label className="text-sm font-medium text-slate-700">Rounds</label>
          <select
            value={nRounds}
            onChange={(e) => setNRounds(parseInt(e.target.value))}
            className="input-field"
          >
            {[10, 15, 20].map((r) => (
              <option key={r} value={r}>
                {r} rounds
              </option>
            ))}
          </select>
        </div>
        <div className="flex flex-col gap-2">
          <button
            onClick={handleDraft}
            disabled={loading}
            className="btn-primary"
          >
            {loading ? (
              <>
                <Loader className="w-4 h-4 animate-spin mr-2" />
                Simulating…
              </>
            ) : (
              <>
                <Play size={18} /> Run Draft
              </>
            )}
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
          <div className="grid grid-cols-1 md:grid-cols-3 gap-6 mb-6">
            <Card className="p-4">
              <h3 className="text-sm font-medium text-slate-500 uppercase tracking-wider">Your Picks</h3>
              <p className="text-2xl font-bold text-slate-900">{result.myPicks.length}</p>
            </Card>
            <Card className="p-4">
              <h3 className="text-sm font-medium text-slate-500 uppercase tracking-wider">Total Cost</h3>
              <p className="text-2xl font-bold text-slate-900">
                £{result.myPicks.reduce((sum, p) => sum + p.price, 0).toFixed(1)}m
              </p>
            </Card>
            <Card className="p-4">
              <h3 className="text-sm font-medium text-slate-500 uppercase tracking-wider">Total xP</h3>
              <p className="text-2xl font-bold text-fpl-600">
                {result.myPicks.reduce((sum, p) => sum + p.ep_next, 0).toFixed(1)}
              </p>
            </Card>
          </div>

          <div className="overflow-x-auto">
            <table className="w-full text-left border-collapse">
              <thead>
                <tr className="border-b border-slate-200 bg-slate-50">
                  <th className="px-4 py-3 text-sm font-semibold text-slate-600">Rd</th>
                  <th className="px-4 py-3 text-sm font-semibold text-slate-600">Pk</th>
                  <th className="px-4 py-3 text-sm font-semibold text-slate-600">Tm</th>
                  <th className="px-4 py-3 text-sm font-semibold text-slate-600">Player</th>
                  <th className="px-4 py-3 text-sm font-semibold text-slate-600">Pos</th>
                  <th className="px-4 py-3 text-sm font-semibold text-slate-600 text-right">Price</th>
                  <th className="px-4 py-3 text-sm font-semibold text-slate-600 text-right">xP</th>
                </tr>
              </thead>
              <tbody>
                {result.picks.map((p) => (
                  <tr
                    key={`${p.round}-${p.pick_in_round}`}
                    className={`border-b border-slate-100 hover:bg-slate-50 transition-colors ${
                      p.is_my_pick ? 'bg-blue-50' : ''
                    }`}
                  >
                    <td className="px-4 py-3 text-right font-mono text-sm">{p.round}</td>
                    <td className="px-4 py-3 text-right font-mono text-sm">{p.pick_in_round}</td>
                    <td className="px-4 py-3 text-right font-mono text-sm">{p.team_id}</td>
                    <td className="px-4 py-3">
                      <div className="font-medium text-slate-900">
                        {p.player_name}
                        {p.is_my_pick && <span className="ml-2 text-xs bg-blue-100 text-blue-600 px-1.5 py-0.5 rounded">YOU</span>}
                      </div>
                    </td>
                    <td className="px-4 py-3">
                      <span
                        className={`text-xs font-bold px-2 py-0.5 rounded ${positionColor(p.position)}`}
                      >
                        {positionShort(p.position)}
                      </span>
                    </td>
                    <td className="px-4 py-3 text-right text-slate-600">
                      £{p.price.toFixed(1)}
                    </td>
                    <td className="px-4 py-3 text-right text-slate-600">
                      {p.ep_next.toFixed(2)}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </div>
  );
}
