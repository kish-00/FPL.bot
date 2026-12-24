import React, { useState, useEffect } from 'react';
import { Card } from '../components/Card';
import { api } from '../lib/api';
import { formatPrice, formatPoints, positionColor, positionShort } from '../lib/utils';
import { Search, Loader, ArrowUpDown } from 'lucide-react';

export function PlayersPage() {
  const [players, setPlayers] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [filter, setFilter] = useState('ALL');
  const [search, setSearch] = useState('');
  const [sortBy, setSortBy] = useState('ep_next');

  useEffect(() => {
    api.players()
      .then((data) => {
        setPlayers(Array.isArray(data) ? data : data.elements || []);
        setLoading(false);
      })
      .catch((err) => {
        setError('Failed to load players. Is the Worker API running?');
        setLoading(false);
      });
  }, []);

  const filtered = players
    .filter((p) => {
      const posMatch =
        filter === 'ALL' ||
        (p.position || positionShort(p.position)) ===
          { GK: 'GK', DEF: 'DEF', MID: 'MID', FWD: 'FWD' }[filter];
      const searchMatch =
        p.web_name?.toLowerCase().includes(search.toLowerCase()) ||
        p.team_name?.toLowerCase().includes(search.toLowerCase());
      return posMatch && searchMatch;
    })
    .sort((a, b) => {
      const aVal = a[sortBy] != null ? a[sortBy] : 0;
      const bVal = b[sortBy] != null ? b[sortBy] : 0;
      return bVal - aVal;
    });

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-3xl font-bold text-slate-900">Player Explorer</h1>
          <p className="text-slate-600 mt-1">
            Browse and filter FPL players by expected points, price, and position
          </p>
        </div>
        <div className="relative">
          <Search className="w-4 h-4 text-slate-400 absolute left-3 top-2.5" />
          <input
            type="text"
            placeholder="Search players or teams…"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            className="input-field pl-9"
          />
        </div>
      </div>

      {error && (
        <div className="bg-amber-50 border border-amber-200 rounded-lg p-4">
          {error}
        </div>
      )}

      <div className="flex gap-3 mb-4">
        <button
          onClick={() => setFilter('ALL')}
          className={`px-4 py-2 rounded-md text-sm font-medium ${
            filter === 'ALL'
              ? 'bg-blue-600 text-white'
              : 'bg-white text-slate-600 border border-slate-300 hover:bg-slate-50'
          }`}
        >
          All
        </button>
        {[
          ['GK', 'Goalkeeper'],
          ['DEF', 'Defender'],
          ['MID', 'Midfielder'],
          ['FWD', 'Forward'],
        ].map(([pos, label]) => (
          <button
            key={pos}
            onClick={() => setFilter(pos)}
            className={`px-4 py-2 rounded-md text-sm font-medium ${
              filter === pos
                ? 'bg-blue-600 text-white'
                : 'bg-white text-slate-600 border border-slate-300 hover:bg-slate-50'
            }`}
          >
            {label}
          </button>
        ))}
        <button
          onClick={() => setSortBy(sortBy === 'ep_next' ? 'form' : 'ep_next')}
          className="px-4 py-2 rounded-md text-sm font-medium bg-white text-slate-600 border border-slate-300 hover:bg-slate-50 flex items-center gap-1"
        >
          Sort by {sortBy === 'ep_next' ? 'xP' : 'Form'}
          <ArrowUpDown size={14} className="ml-1" />
        </button>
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
                <th className="px-4 py-3 text-sm font-semibold text-slate-600 text-right">xP</th>
                <th className="px-4 py-3 text-sm font-semibold text-slate-600 text-right">Form</th>
                <th className="px-4 py-3 text-sm font-semibold text-slate-600 text-right">Own %</th>
              </tr>
            </thead>
            <tbody>
              {filtered.slice(0, 50).map((p) => (
                <tr
                  key={p.id}
                  className="border-b border-slate-100 hover:bg-slate-50 transition-colors"
                >
                  <td className="px-4 py-3">
                    <div className="font-medium text-slate-900">{p.web_name}</div>
                  </td>
                  <td className="px-4 py-3">
                    <span
                      className={`text-xs font-bold px-2 py-0.5 rounded ${positionColor(p.position)}`}
                    >
                      {positionShort(p.position)}
                    </span>
                  </td>
                  <td className="px-4 py-3 text-slate-600">{p.team_name}</td>
                  <td className="px-4 py-3 text-right font-medium text-slate-900">
                    {formatPrice(p.now_cost || p.price * 10)}
                  </td>
                  <td className="px-4 py-3 text-right text-blue-600 font-medium">
                    {formatPoints(p.ep_next || 0)}
                  </td>
                  <td className="px-4 py-3 text-right text-slate-600">
                    {formatPoints(p.form || 0)}
                  </td>
                  <td className="px-4 py-3 text-right text-slate-600">
                    {p.selected_by_percent?.toFixed(1) || '—'}%
                  </td>
                </tr>
              ))}
              {filtered.length === 0 && (
                <tr>
                  <td colSpan="7" className="px-4 py-8 text-center text-slate-500">
                    No players found
                  </td>
                </tr>
              )}
              {filtered.length > 50 && (
                <tr>
                  <td colSpan="7" className="px-4 py-4 text-center text-slate-500 text-sm">
                    Showing top 50 of {filtered.length} players
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}
