import React, { useEffect, useMemo, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import {
  useBootstrap,
  useEntry,
  useFixtures,
  useSavedEntryId,
  setSavedEntryId,
  indexPlayers,
  teamMap,
  fixturesForEvent,
  nextEvent,
  squadValue,
  availability,
  fixtureForTeam,
  formatPoints,
  formatPrice,
  POS,
  elementTypeOf,
  POS_TONE,
} from '../lib/fpl';
import { Alert, EmptyState, FdrBadge, PageHeader, Section, Spinner, Stat } from '../components/ui';
import { SquadTable } from '../components/SquadTable';
import { ArrowRight, Lightbulb, Search, TrendingUp } from 'lucide-react';

const HIT_COST = 4;
const MIN_NET_GAIN = 0; // a free transfer must gain expected points
const MIN_NET_GAIN_FOR_HITS = 1; // a paid transfer must beat the 4pt hit by a clear margin
const MIN_XP_GAIN = 0.5;

/**
 * Build transfer suggestions from the visitor's real squad.
 *
 * Rules, in order:
 *  1. Same-position replacements only; unavailable players are never bought.
 *  2. Must be affordable against the bank (re-checked as the bank is spent).
 *  3. Free transfers are allocated to the highest-xP moves; extras cost −4 pts.
 *  4. Only moves with positive net gain (xP − hit) are shown; paid moves
 *     must clear the hit by a full point to be worth the risk.
 */
export function buildRecommendations({ squadPlayers, players, bank, freeTransfers, allowHits }) {
  const squadIds = new Set(squadPlayers.map((p) => Number(p.id)));
  let remainingBank = Number(bank) || 0;
  const ft = Number(freeTransfers) || 0;
  const usedInIds = new Set();
  const candidates = [];
  // Max 3 players per club in FPL: count the squad's clubs, and remember
  // buys as they are recommended so later moves respect the rule too.
  const squadClubCount = new Map();
  const clubOf = (p) => String(p.team ?? '');
  for (const p of squadPlayers) {
    const club = clubOf(p);
    squadClubCount.set(club, (squadClubCount.get(club) || 0) + 1);
  }
  const clubRoom = (club, outClub) =>
    !club || (squadClubCount.get(club) || 0) - (club === outClub ? 1 : 0) < 3;

  for (const out of squadPlayers) {
    const type = elementTypeOf(out);
    const outClub = clubOf(out);
    const samePos = players.filter(
      (p) =>
        elementTypeOf(p) === type &&
        p.id !== out.id &&
        !squadIds.has(Number(p.id)) &&
        availability(p).ok &&
        clubRoom(clubOf(p), outClub),
    );
    samePos.sort((a, b) => (Number(b.ep_next) || 0) - (Number(a.ep_next) || 0));

    for (const candidate of samePos) {
      const costDelta = (Number(candidate.now_cost) - Number(out.now_cost)) / 10;
      const xpGain = (Number(candidate.ep_next) || 0) - (Number(out.ep_next) || 0);
      if (xpGain <= MIN_XP_GAIN) continue;
      candidates.push({ player_out: out, player_in: candidate, xp_gain: xpGain, cost_delta: costDelta });
    }
  }

  candidates.sort((a, b) => b.xp_gain - a.xp_gain);
  let transfersUsed = 0;
  const recommendations = [];
  const soldOuts = new Set();
  for (const c of candidates) {
    if (soldOuts.has(Number(c.player_out.id))) continue; // this player is already sold
    if (usedInIds.has(c.player_in.id)) continue; // each replacement used once
    if (c.cost_delta > remainingBank) continue; // aggregate bank re-check
    const willHit = transfersUsed >= ft;
    if (willHit && !allowHits) continue;
    const netGain = c.xp_gain - (willHit ? HIT_COST : 0);
    if (netGain <= (willHit ? MIN_NET_GAIN_FOR_HITS : MIN_NET_GAIN)) continue;
    // Max 3 per club, counting this move's sale and earlier recommendations.
    const inClub = clubOf(c.player_in);
    const outClub = clubOf(c.player_out);
    if (inClub && ((squadClubCount.get(inClub) || 0) - (inClub === outClub ? 1 : 0)) >= 3) continue;
    transfersUsed += 1;
    remainingBank -= c.cost_delta;
    usedInIds.add(c.player_in.id);
    soldOuts.add(Number(c.player_out.id));
    squadClubCount.set(inClub, (squadClubCount.get(inClub) || 0) + 1);
    squadClubCount.set(outClub, Math.max(0, (squadClubCount.get(outClub) || 0) - 1));
    recommendations.push({ ...c, hit: willHit, net_gain: netGain });
  }

  recommendations.sort((a, b) => b.net_gain - a.net_gain);
  const hitCount = recommendations.filter((r) => r.hit).length;
  return {
    recommendations,
    totalHitCost: hitCount * HIT_COST,
    totalNetGain: recommendations.reduce((sum, r) => sum + r.net_gain, 0),
  };
}

export function TransfersPage() {
  const navigate = useNavigate();
  const savedEntryId = useSavedEntryId();
  const { data: bootstrap } = useBootstrap();
  const { data: fixtures } = useFixtures();

  // Entry resolution: ?entry=<id> in the URL wins, else the remembered team.
  const urlEntry = useMemo(() => {
    const raw = new URLSearchParams(window.location.search).get('entry');
    const n = raw ? parseInt(raw, 10) : NaN;
    return Number.isFinite(n) && n > 0 ? n : null;
  }, []);
  const [entryId, setEntryId] = useState(urlEntry || savedEntryId);
  const { entry, loading: entryLoading, error: entryError } = useEntry(entryId);
  const [allowHits, setAllowHits] = useState(true);
  const [result, setResult] = useState(null);
  const [changing, setChanging] = useState(!entryId);

  const players = useMemo(() => (bootstrap?.elements || []).filter((p) => elementTypeOf(p) && !p.removed), [bootstrap]);
  const playersById = useMemo(() => indexPlayers(bootstrap?.elements), [bootstrap]);
  const teams = useMemo(() => teamMap(bootstrap?.teams), [bootstrap]);
  const plannedEvent = useMemo(() => nextEvent(bootstrap?.events || []), [bootstrap]);
  const fixturesMap = useMemo(
    () => fixturesForEvent(fixtures || [], plannedEvent?.id),
    [fixtures, plannedEvent],
  );

  const squadPlayers = useMemo(
    () => (entry?.picks || []).map((pk) => playersById.get(Number(pk.element))).filter(Boolean),
    [entry, playersById],
  );

  // Remember whichever team the page resolved to.
  useEffect(() => {
    if (entryId) setSavedEntryId(entryId);
  }, [entryId]);

  const load = (id) => {
    setResult(null);
    setChanging(false);
    setEntryId(id);
    setSavedEntryId(id);
  };

  const handleOptimize = () => {
    if (!entry) return;
    setResult(
      buildRecommendations({
        squadPlayers,
        players,
        bank: entry.bank,
        freeTransfers: entry.free_transfers,
        allowHits,
      }),
    );
  };

  if (!entryId) {
    return (
      <div className="space-y-6">
        <PageHeader
          eyebrow="Transfers"
          title="Suggestions for your squad"
          subtitle="Transfer advice is personal — enter your FPL entry ID once and it’s remembered in this browser."
        />
        <Section title="Find your team">
          <EntryForm onSubmit={load} />
          <p className="mt-3 text-xs text-muted">
            No idea where the ID is? It’s the number in the URL on the FPL “Points” page.{' '}
            <Link to="/#lookup" className="underline font-semibold text-accent">See an example</Link>.
          </p>
        </Section>
      </div>
    );
  }

  if (entryLoading) return <Spinner label={`Loading entry #${entryId}…`} />;

  if (entryError || !entry) {
    return (
      <div className="space-y-4">
        <PageHeader eyebrow="Transfers" title="Transfer suggestions" />
        <Alert tone="warning" title={`Couldn’t load entry #${entryId}`}>
          {entryError?.message || 'The entry could not be resolved from the public FPL API.'}
        </Alert>
        <Section title="Try another team">
          <EntryForm initial={String(entryId)} onSubmit={load} />
        </Section>
      </div>
    );
  }

  const highlight = result ? new Set(result.recommendations.map((r) => Number(r.player_out.id))) : null;

  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow="Transfers"
        title="Suggestions for your squad"
        subtitle={
          <>
            <span className="font-medium text-ink">{entry.player_name}</span> · Entry #{entry.entry_id ?? entryId} · squad as of the latest picks
          </>
        }
      >
        <button type="button" className="btn btn-ghost btn-sm" onClick={() => setChanging((c) => !c)} aria-expanded={changing}>
          <Search size={14} aria-hidden="true" /> Change team
        </button>
        <button type="button" className="btn btn-primary" onClick={handleOptimize} disabled={!squadPlayers.length}>
          <TrendingUp size={18} aria-hidden="true" /> Find transfers
        </button>
      </PageHeader>

      {changing && <EntryForm initial={String(entryId)} onSubmit={load} onCancel={() => setChanging(false)} autoFocus />}

      <div className="grid grid-cols-2 lg:grid-cols-4 gap-3">
        <Stat label="In the bank" value={entry.bank != null ? formatPrice(entry.bank * 10) : '—'} hint="Spendable this gameweek" />
        <Stat
          label="Free transfers"
          value={entry.free_transfers != null ? entry.free_transfers : '—'}
          hint={`Each extra move costs −${HIT_COST} pts`}
        />
        <Stat label="Squad value" value={formatPrice(squadValue(squadPlayers) * 10)} hint={`${squadPlayers.length} players`} />
        <Stat
          label="Moves suggested"
          value={result ? result.recommendations.length : '—'}
          hint={result ? (result.totalHitCost > 0 ? `−${result.totalHitCost} pt hit in total` : 'All free') : 'Press “Find transfers”'}
          tone={result && result.totalHitCost > 0 ? 'warning' : 'accent'}
        />
      </div>

      <Section title="Your squad" subtitle={`Highlighting = proposed out · fixture difficulty shown for GW${plannedEvent?.id ?? ''}`} flush>
        <SquadTable players={squadPlayers} teams={teams} fixturesMap={fixturesMap} highlight={highlight} caption={`Squad for entry ${entryId}`} />
      </Section>

      <Section title="Options">
        <label className="inline-flex items-start gap-3 cursor-pointer">
          <input
            type="checkbox"
            className="mt-0.5 w-4 h-4 accent-[#37003c] cursor-pointer"
            checked={allowHits}
            onChange={(e) => {
              setAllowHits(e.target.checked);
              setResult(null);
            }}
          />
          <span>
            <span className="font-semibold text-ink">Suggest paid transfers</span>
            <span className="block text-sm text-muted">
              Allow moves beyond your free transfers. Each one costs −{HIT_COST} points and must still come out ahead.
            </span>
          </span>
        </label>
      </Section>

      {result && (
        <Section
          title={result.recommendations.length ? `Recommended moves (${result.recommendations.length})` : 'Recommended moves'}
          subtitle="Ranked by net gain — expected points gained minus any hit cost"
          flush={result.recommendations.length > 0}
        >
          {result.recommendations.length === 0 ? (
            <EmptyState icon={Lightbulb} title="No transfer clears the bar this week">
              Holding is a valid move. Every candidate either gained too little expected points,
              cost more than your bank, or lost points after the hit.{allowHits ? null : ' Try allowing paid transfers if you’re chasing a bigger upgrade.'}
            </EmptyState>
          ) : (
            <>
              <div className="px-5 pb-4">
                <Alert tone={result.totalHitCost > 0 ? 'warning' : 'success'} title={summaryLine(result)}>
                  {result.totalHitCost > 0
                    ? `Taken together these moves cost −${result.totalHitCost} points. Only make them if you expect the ${result.totalNetGain.toFixed(1)} net points over several gameweeks.`
                    : 'All moves fit inside your free transfers — no points hit.'}
                </Alert>
              </div>
              <div className="overflow-x-auto">
                <table className="tbl">
                  <caption className="sr-only">Recommended transfers</caption>
                  <thead>
                    <tr>
                      <th scope="col">Out</th>
                      <th scope="col" aria-label="Replace with" />
                      <th scope="col">In</th>
                      <th scope="col" className="hidden md:table-cell">Next fixture</th>
                      <th scope="col" className="num">xP gain</th>
                      <th scope="col" className="num">Cost</th>
                      <th scope="col" className="num">Hit</th>
                      <th scope="col" className="num">Net gain</th>
                    </tr>
                  </thead>
                  <tbody>
                    {result.recommendations.map((rec, i) => (
                      <tr key={i}>
                        <td className="whitespace-nowrap">
                          <span className="text-muted line-through">{rec.player_out.web_name}</span>{' '}
                          <span className="text-xs text-muted">{POS[elementTypeOf(rec.player_out)]?.code}</span>
                        </td>
                        <td className="text-muted" aria-hidden="true"><ArrowRight size={16} /></td>
                        <td className="whitespace-nowrap">
                          <span className="font-semibold text-ink">{rec.player_in.web_name}</span>{' '}
                          <span className={`badge ${POS_TONE[elementTypeOf(rec.player_in)] || 'badge-neutral'} ml-1`}>
                            {POS[elementTypeOf(rec.player_in)]?.code}
                          </span>
                        </td>
                        <td className="hidden md:table-cell whitespace-nowrap text-muted">
                          {(() => {
                            const fx = fixtureForTeam(rec.player_in.team, fixturesMap.get(Number(rec.player_in.team)), teams);
                            return fx ? (
                              <span className="inline-flex items-center gap-2">
                                {fx.opponent} <span>({fx.venue})</span> <FdrBadge n={fx.difficulty} />
                              </span>
                            ) : (
                              'No fixture'
                            );
                          })()}
                        </td>
                        <td className="num text-success">{formatPoints(rec.xp_gain, 2)}</td>
                        <td className={`num ${rec.cost_delta > 0 ? 'text-danger' : 'text-muted'}`}>
                          {rec.cost_delta === 0 ? '£0.0m' : `${rec.cost_delta > 0 ? '+' : '−'}£${Math.abs(rec.cost_delta).toFixed(1)}m`}
                        </td>
                        <td className={`num ${rec.hit ? 'text-warning' : 'text-muted'}`}>{rec.hit ? `−${HIT_COST}` : '0'}</td>
                        <td className="num">
                          {formatPoints(rec.net_gain, 1)}
                          <div className="text-2xs font-semibold uppercase tracking-wider text-muted">
                            {rec.net_gain >= 4 ? 'Strong' : 'Marginal'}
                          </div>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </>
          )}
        </Section>
      )}

      <details className="card-flat text-sm">
        <summary className="font-semibold text-ink cursor-pointer">How these suggestions are built</summary>
        <ul className="mt-3 space-y-1.5 text-muted list-disc pl-5">
          <li>Same-position replacements only, and injured or doubtful players are never suggested.</li>
          <li>Free transfers go to the moves with the biggest expected-points gain; further moves cost −{HIT_COST} points each.</li>
          <li>Every move must fit your bank (re-checked as the bank is spent) and end up with positive net gain — paid moves by at least a full point.</li>
          <li>
            Expected points are FPL’s own <em>xP</em> for the next fixture. This is a fast preview — the full solver in the{' '}
            <code className="font-mono text-xs bg-neutral-soft px-1 rounded">fplbot</code> CLI plans several gameweeks ahead.
          </li>
        </ul>
      </details>
    </div>
  );
}

function summaryLine(result) {
  const n = result.recommendations.length;
  const hits = result.recommendations.filter((r) => r.hit).length;
  const move = `${n} transfer${n === 1 ? '' : 's'}`;
  const hit = hits > 0 ? `−${hits * HIT_COST} pt hit` : 'no hit';
  return `${move} · ${hit} · +${result.totalNetGain.toFixed(1)} net EP next GW`;
}

function EntryForm({ initial = '', onSubmit, onCancel, autoFocus = false }) {
  const [value, setValue] = useState(initial);
  const [invalid, setInvalid] = useState(false);
  const id = React.useId();
  return (
    <form
      className="flex flex-col sm:flex-row sm:items-end gap-3"
      onSubmit={(e) => {
        e.preventDefault();
        const n = parseInt(value, 10);
        if (!Number.isFinite(n) || n <= 0) {
          setInvalid(true);
          return;
        }
        onSubmit(n);
      }}
    >
      <div className="flex-1">
        <label htmlFor={id} className="field-label">
          FPL entry ID
        </label>
        <input
          id={id}
          type="text"
          inputMode="numeric"
          autoFocus={autoFocus}
          value={value}
          onChange={(e) => {
            setValue(e.target.value);
            setInvalid(false);
          }}
          placeholder="e.g. 123456"
          aria-invalid={invalid}
          className="input-field max-w-xs"
        />
        {invalid && <p className="text-xs text-danger mt-1">Enter digits only.</p>}
      </div>
      <div className="flex gap-2">
        <button type="submit" className="btn btn-primary btn-sm">
          Load team
        </button>
        {onCancel && (
          <button type="button" className="btn btn-ghost btn-sm" onClick={onCancel}>
            Cancel
          </button>
        )}
      </div>
    </form>
  );
}
