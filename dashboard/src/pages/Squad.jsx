import React, { useMemo, useState } from 'react';
import { Link } from 'react-router-dom';
import { useBootstrap, availability, formatPoints, formatPrice, elementTypeOf, POS, POS_TONE } from '../lib/fpl';
import { Alert, Badge, EmptyState, PageHeader, Section, Spinner, Stat } from '../components/ui';
import { ArrowRight, Play, Wand2 } from 'lucide-react';

const MIN_OUT = { 1: 1, 2: 3, 3: 2, 4: 1 }; // starting-XI minimums per position
const GK = 1;
const etypeOf = (p) => elementTypeOf(p);

/**
 * Greedy draft builder (FPL rules: 2 GK, 5 DEF, 5 MID, 3 FWD, max 3 per club,
 * budget). Highest expected points first within each slot. A quick preview for
 * brand-new squads — personal plans live on My Team / Transfers.
 */
export function buildDraftSquad(elements, budget) {
  const pool = elements.filter((p) => availability(p).ok && elementTypeOf(p) && (Number(p.now_cost) || 0) > 0);
  const quotas = [[1, 2], [2, 5], [3, 5], [4, 3]];
  const xp = (p) => Number(p.ep_next) || 0;
  const price = (p) => (Number(p.now_cost) || 0) / 10;
  const clubCount = new Map();
  const bump = (club, n) => clubCount.set(club, (clubCount.get(club) || 0) + n);
  const squad = [];

  // 1. Fill every slot with the cheapest eligible player — always feasible.
  for (const [etype, count] of quotas) {
    const cheap = pool
      .filter((p) => elementTypeOf(p) === etype)
      .sort((a, b) => price(a) - price(b) || xp(b) - xp(a));
    let picked = 0;
    for (const p of cheap) {
      if (picked >= count) break;
      if (squad.some((s) => s.id === p.id) || (clubCount.get(p.team) || 0) >= 3) continue;
      squad.push(p);
      bump(p.team, 1);
      picked += 1;
    }
    if (picked < count) {
      return { error: `The player pool can’t fill every ${POS[etype]?.name} slot.` };
    }
  }

  // 2. Repeatedly apply the single best affordable upgrade until none is left.
  const spentNow = () => squad.reduce((sum, p) => sum + price(p), 0);

  // A full squad must fit inside the budget before any upgrade is attempted.
  const baseCost = spentNow();
  if (baseCost > budget) {
    return {
      error: `Even the cheapest legal squad this builder finds costs £${baseCost.toFixed(1)}m — raise the budget to at least £${baseCost.toFixed(1)}m.`,
    };
  }

  let guard = 0;
  while (guard < 200) {
    guard += 1;
    let best = null;
    for (let i = 0; i < squad.length; i++) {
      const cur = squad[i];
      const room = budget - spentNow() + price(cur);
      const candidates = pool.filter(
        (p) =>
          elementTypeOf(p) === etypeOf(cur) &&
          !squad.some((s) => s.id === p.id) &&
          price(p) <= room &&
          ((clubCount.get(p.team) || 0) - (p.team === cur.team ? 1 : 0)) < 3,
      );
      for (const c of candidates) {
        const gain = xp(c) - xp(cur);
        if (gain <= 0) continue;
        if (!best || gain > best.gain || (gain === best.gain && price(c) < price(best.c))) {
          best = { i, c, gain };
        }
      }
    }
    if (!best) break;
    const old = squad[best.i];
    bump(old.team, -1);
    bump(best.c.team, 1);
    squad[best.i] = best.c;
  }

  const byPos = (t) => squad.filter((p) => elementTypeOf(p) === t).sort((a, b) => (Number(b.ep_next) || 0) - (Number(a.ep_next) || 0));
  const starters = [];
  for (const [etype, n] of Object.entries(MIN_OUT)) starters.push(...byPos(Number(etype)).slice(0, n));
  const rest = squad
    .filter((p) => !starters.some((s) => s.id === p.id) && elementTypeOf(p) !== GK)
    .sort((a, b) => (Number(b.ep_next) || 0) - (Number(a.ep_next) || 0));
  starters.push(...rest.slice(0, 11 - starters.length));
  const bench = squad.filter((p) => !starters.some((s) => s.id === p.id));
  const ranked = [...starters].sort((a, b) => (Number(b.ep_next) || 0) - (Number(a.ep_next) || 0));
  const captain = ranked[0];
  const vice = ranked[1];
  const startXp = starters.reduce((sum, p) => sum + (Number(p.ep_next) || 0), 0);

  return {
    squad,
    starters,
    bench,
    captain,
    vice,
    spent: spentNow(),
    startXp,
    totalXp: startXp + (Number(captain?.ep_next) || 0),
  };
}

const XI = ({ players, captain, vice }) => (
  <ol className="space-y-1">
    {players.map((p) => (
      <li key={p.id} className="flex items-center justify-between gap-3 px-3 py-2 rounded-lg bg-background">
        <span className="flex items-center gap-2 min-w-0">
          <span className="font-semibold text-ink">{p.web_name}</span>
          <span className={`badge ${POS_TONE[elementTypeOf(p)] || 'badge-neutral'}`}>{POS[elementTypeOf(p)]?.code}</span>
          {p.id === captain?.id && <Badge tone="accent">C</Badge>}
          {p.id === vice?.id && <Badge tone="neutral">V</Badge>}
        </span>
        <span className="flex items-center gap-3 text-sm text-muted whitespace-nowrap">
          <span className="text-ink font-medium">{formatPrice(p.now_cost)}</span>
          <span className="w-10 text-right text-accent font-semibold">{formatPoints(p.ep_next)}</span>
        </span>
      </li>
    ))}
  </ol>
);

export function SquadPage() {
  const { data: bootstrap } = useBootstrap();
  const [budget, setBudget] = useState(100);
  const [result, setResult] = useState(null);

  const elements = useMemo(() => (bootstrap?.elements || []).filter((p) => !p.removed), [bootstrap]);
  const budgetOk = Number.isFinite(budget) && budget >= 40 && budget <= 150;

  const build = () => {
    if (!budgetOk) return;
    setResult(buildDraftSquad(elements, Number(budget)));
  };

  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow="Squad Builder"
        title="Draft a squad from scratch"
        subtitle="For brand-new squads: a quick, rule-abiding draft by expected points. Already have a team? Use My Team for personal advice."
      />

      <Section title="Set your budget">
        <div className="flex flex-col sm:flex-row sm:items-end gap-3">
          <div>
            <label htmlFor="budget" className="field-label">
              Budget (£m)
            </label>
            <input
              id="budget"
              type="number"
              inputMode="decimal"
              value={budget}
              min={40}
              max={150}
              step={0.1}
              onChange={(e) => {
                setBudget(parseFloat(e.target.value));
                setResult(null);
              }}
              className="input-field w-32"
            />
          </div>
          <button type="button" className="btn btn-primary" onClick={build} disabled={!bootstrap || !budgetOk}>
            <Play size={16} aria-hidden="true" /> Build squad
          </button>
          <p className="text-xs text-muted sm:ml-auto max-w-sm">
            2 goalkeepers, 5 defenders, 5 midfielders, 3 forwards, max 3 per club. The captain is the highest-xP starter.
          </p>
        </div>
      </Section>

      {!bootstrap && <Spinner label="Loading players…" />}

      {result && 'error' in result && (
        <Alert tone="warning" title="Couldn’t build a full squad">
          {result.error}
        </Alert>
      )}

      {result && !('error' in result) && (
        <>
          <div className="grid grid-cols-2 lg:grid-cols-4 gap-3">
            <Stat label="Expected points" value={formatPoints(result.totalXp)} hint="Starting XI + captain, next fixture" tone="accent" />
            <Stat label="Spent" value={formatPrice(result.spent * 10)} hint={`of £${Number(budget).toFixed(1)}m`} />
            <Stat label="Left in bank" value={formatPrice(Math.max(0, Number(budget) - result.spent) * 10)} hint="For your first transfer" />
            <Stat label="Captain / Vice" value={`${result.captain?.web_name || '—'} / ${result.vice?.web_name || '—'}`} hint="Highest-xP starters" />
          </div>

          <div className="grid lg:grid-cols-[1.4fr_1fr] gap-6">
            <Section title="Starting XI">
              <XI players={result.starters} captain={result.captain} vice={result.vice} />
            </Section>
            <Section title="Bench">
              <XI players={result.bench} captain={result.captain} vice={result.vice} />
            </Section>
          </div>

          <Alert tone="info" title="This is a quick preview">
            It ranks by FPL’s expected points alone and ignores fixtures, form and your bank. For a plan around{' '}
            <strong>your</strong> squad — transfers with hit costs, captain by fixture —{' '}
            <Link to="/#lookup" className="underline font-semibold">look up your entry ID</Link>.
          </Alert>
        </>
      )}

      {!result && bootstrap && (
        <EmptyState icon={Wand2} title="Pick a budget and press “Build squad”">
          Already have a team? <Link to="/#lookup" className="underline font-semibold text-accent">Find it here</Link>{' '}
          <ArrowRight size={14} className="inline" aria-hidden="true" />
        </EmptyState>
      )}
    </div>
  );
}
