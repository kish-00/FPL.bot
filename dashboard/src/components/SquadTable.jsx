import React from 'react';
import { POS, POS_TONE, availability, elementTypeOf, fixtureForTeam, formatPoints, formatPrice, groupedSquad } from '../lib/fpl';
import { FdrBadge, EmptyState } from './ui';

/**
 * Squad table grouped GK → DEF → MID → FWD. Shared by My Team and Transfers so
 * the two pages never disagree about what the squad looks like.
 *
 * @param players    element objects for the 15 (or fewer) picked players
 * @param teams       Map teamId → team (from bootstrap)
 * @param fixturesMap Map teamId → fixture for the planned gameweek
 * @param highlight   Set of element ids to mark (e.g. proposed transfer-outs)
 */
export function SquadTable({ players = [], teams, fixturesMap, highlight, caption }) {
  const groups = groupedSquad(players);
  if (!groups.length) {
    return <EmptyState title="No squad data available" />;
  }
  return (
    <div className="overflow-x-auto">
      <table className="tbl">
        {caption && <caption className="sr-only">{caption}</caption>}
        <thead>
          <tr>
            <th scope="col">Player</th>
            <th scope="col">Pos</th>
            <th scope="col" className="hidden sm:table-cell">Team</th>
            <th scope="col" className="num">Price</th>
            <th scope="col" className="hidden sm:table-cell num">Form</th>
            <th scope="col" className="num">xP</th>
            <th scope="col" className="hidden md:table-cell">Next fixture</th>
          </tr>
        </thead>
        {groups.map((g) => (
          <React.Fragment key={g.type}>
            <tbody>
              <tr className="group-row">
                <td colSpan={7}>{POS[g.type]?.name || 'Players'}{` · ${g.players.length}`}</td>
              </tr>
              {g.players.map((p) => {
                const type = elementTypeOf(p);
                const avail = availability(p);
                const fx = fixturesMap ? fixtureForTeam(p.team, fixturesMap.get(Number(p.team)), teams) : null;
                const marked = highlight && highlight.has(Number(p.id));
                return (
                  <tr key={p.id} className={marked ? 'bg-danger-soft/40' : undefined}>
                    <td>
                      <div className="flex items-center gap-2 min-w-[9rem]">
                        <span
                          className={`w-2 h-2 rounded-full shrink-0 ${avail.tone === 'success' ? 'bg-success' : avail.tone === 'warning' ? 'bg-amber-500' : avail.tone === 'danger' ? 'bg-danger' : 'bg-muted'}`}
                          aria-hidden="true"
                        />
                        <span className={`font-semibold ${marked ? 'text-danger line-through' : 'text-ink'}`}>{p.web_name}</span>
                        {!avail.ok && (
                          <span className="text-2xs font-semibold uppercase tracking-wide text-warning" title={p.news || avail.label}>
                            {avail.label}
                          </span>
                        )}
                      </div>
                      {p.news && !avail.ok && (
                        <p className="text-xs text-muted mt-0.5 pl-4 max-w-xs truncate" title={p.news}>
                          {p.news}
                        </p>
                      )}
                    </td>
                    <td>
                      <span className={`badge ${POS_TONE[type] || 'badge-neutral'}`}>{POS[type]?.code || '—'}</span>
                    </td>
                    <td className="hidden sm:table-cell text-muted">{p.team_name || teams?.get(Number(p.team))?.short_name || '—'}</td>
                    <td className="num">{formatPrice(p.now_cost)}</td>
                    <td className="hidden sm:table-cell num text-muted">{formatPoints(p.form)}</td>
                    <td className="num text-accent">{formatPoints(p.ep_next)}</td>
                    <td className="hidden md:table-cell whitespace-nowrap">
                      {fx ? (
                        <span className="inline-flex items-center gap-2">
                          <span className="text-ink font-medium">{fx.opponent}</span>
                          <span className="text-xs text-muted">({fx.venue})</span>
                          <FdrBadge n={fx.difficulty} />
                        </span>
                      ) : (
                        <span className="text-muted text-xs">No fixture</span>
                      )}
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </React.Fragment>
        ))}
      </table>
    </div>
  );
}
