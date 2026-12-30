import React, { useState, useEffect } from 'react';
import { Card } from '../components/Card';
import { useParams } from 'react-router-dom';
import { api } from '../lib/api';

export function EntryPage() {
  const { entryId } = useParams();
  const [entry, setEntry] = useState(null);
  const [players, setPlayers] = useState([]); // id -> { web_name }
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  useEffect(() => {
    if (!entryId) return;
    // Persist the last viewed entry so it survives reloads / deep links.
    try {
      window.localStorage.setItem('fplbot:lastEntryId', String(entryId));
    } catch {
      // localStorage unavailable in private mode — non-fatal.
    }

    let cancelled = false;
    Promise.all([
      fetch(`/api/entry/${entryId}`).then((r) => {
        if (!r.ok) throw new Error('Entry not found');
        return r.json();
      }),
      api.bootstrap().then((b) => (b.elements || []).map((e) => ({ id: e.id, web_name: e.web_name }))),
    ])
      .then(([entryData, playerList]) => {
        if (!cancelled) {
          setEntry(entryData);
          setPlayers(playerList);
          setLoading(false);
        }
      })
      .catch((err) => {
        if (!cancelled) {
          setError(err.message);
          setLoading(false);
        }
      });
    return () => {
      cancelled = true;
    };
  }, [entryId]);

  const playerName = (elementId) => {
    const p = players.find((pl) => pl.id === elementId);
    return p ? p.web_name : `Element #${elementId}`;
  };

  if (error) {
    return (
      <div className="space-y-6">
        <div className="bg-amber-50 border border-amber-200 rounded-xl p-6">
          <h2 className="text-lg font-bold text-amber-900">Entry not found</h2>
          <p className="text-amber-800 mt-2">{error}</p>
          <p className="text-sm text-amber-700 mt-2">
            The Worker API may not have authentication cookies for this entry.
          </p>
        </div>
      </div>
    );
  }

  const picks = entry && entry.picks ? entry.picks : [];

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-4xl font-display font-bold text-ink">
            Entry #{entryId}
          </h1>
          <p className="text-muted mt-1">
            {entry && entry.player_name ? entry.player_name : 'Loading squad…'}
          </p>
        </div>
      </div>

      {loading ? (
        <div className="flex justify-center py-20">
          <div className="w-8 h-8 animate-spin rounded-full border-4 border-accent border-t-transparent" />
        </div>
      ) : (
        <>
          <div className="grid grid-cols-1 md:grid-cols-4 gap-6 mb-8">
            <Card>
              <p className="text-sm font-medium text-muted uppercase tracking-wider">
                Squad Size
              </p>
              <p className="text-3xl font-bold text-ink">
                {entry && entry.squad_size ? entry.squad_size : '—'}
              </p>
            </Card>
            <Card>
              <p className="text-sm font-medium text-muted uppercase tracking-wider">
                Bank
              </p>
              <p className="text-3xl font-bold text-ink">
                {entry && entry.bank != null ? '£' + entry.bank.toFixed(1) + 'm' : '—'}
              </p>
            </Card>
            <Card>
              <p className="text-sm font-medium text-muted uppercase tracking-wider">
                Free Transfers
              </p>
              <p className="text-3xl font-bold text-ink">
                {entry && entry.free_transfers != null ? entry.free_transfers : '—'}
              </p>
            </Card>
            <Card>
              <p className="text-sm font-medium text-muted uppercase tracking-wider">
                Latest Plan
              </p>
              <p className="text-3xl font-bold text-ink">Via /agent</p>
            </Card>
          </div>

          <Card>
            <h3 className="text-lg font-display font-bold text-ink mb-4 flex items-center gap-2">
              Squad Picks
            </h3>
            {picks.length > 0 ? (
              <div className="overflow-x-auto">
                <table className="w-full text-left border-collapse">
                  <thead>
                    <tr className="border-b border-border bg-slate-light">
                      <th className="px-4 py-3 text-sm font-semibold text-muted">
                        Player
                      </th>
                      <th className="px-4 py-3 text-sm font-semibold text-muted">
                        Element
                      </th>
                      <th className="px-4 py-3 text-sm font-semibold text-muted">
                        Position
                      </th>
                    </tr>
                  </thead>
                  <tbody>
                    {picks.map((p) => (
                      <tr
                        key={p.element}
                        className="border-b border-border/50"
                      >
                        <td className="px-4 py-3 text-slate-600">
                          {playerName(p.element)}
                        </td>
                        <td className="px-4 py-3 text-slate-600">
                          {p.element}
                        </td>
                        <td className="px-4 py-3 text-slate-600">
                          {p.position}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            ) : (
              <p className="text-muted text-center py-8">
                No squad data available.
              </p>
            )}
          </Card>
        </>
      )}
    </div>
  );
}
