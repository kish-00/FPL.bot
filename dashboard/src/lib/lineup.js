/**
 * Client-side gameweek lineup builder for the visitor's own squad.
 *
 * Produces a legal starting XI (1 GK, ≥3 DEF, ≥2 MID, ≥1 FWD, ≤5/≤5/≤3),
 * a bench in auto-substitution order (keeper first, then outfielders by
 * expected points), and captain/vice-captain picks — all from FPL's own
 * expected points for the next fixture. Unavailable players only enter the
 * XI if the squad cannot otherwise field eleven.
 *
 * Pure functions: no React, no network. The Plan page labels the result as a
 * browser-side computation, distinct from the published agent plan.
 */
import { availability, elementTypeOf, fixtureForTeam, formatPoints } from './fpl';

const CAPS = { 2: 5, 3: 5, 4: 3 }; // outfield maxima per formation
const MINS = { 2: 3, 3: 2, 4: 1 }; // outfield minima (FPL legal formations)

export function buildLineup({ squad = [], teams, fixturesMap }) {
  const type = (p) => elementTypeOf(p);
  const xp = (p) => Number(p.ep_next) || 0;
  const byXp = (a, b) => xp(b) - xp(a);

  const fit = squad.filter((p) => availability(p).ok);
  const unfit = squad.filter((p) => !availability(p).ok);

  // ── Keeper: the best available one always starts ─────────────────────
  const keepers = fit.filter((p) => type(p) === 1).sort(byXp);
  const starters = [];
  const counts = { 1: 0, 2: 0, 3: 0, 4: 0 };
  if (keepers[0]) {
    starters.push(keepers[0]);
    counts[1] += 1;
  }

  // ── Mandatory outfield minima first, then best-remaining by xP ────────
  const outfield = { 2: [], 3: [], 4: [] };
  for (const p of fit) {
    const t = type(p);
    if (CAPS[t]) outfield[t].push(p);
  }
  for (const t of [2, 3, 4]) outfield[t].sort(byXp);
  for (const [t, n] of Object.entries(MINS)) {
    const take = outfield[t].splice(0, n);
    starters.push(...take);
    counts[t] += take.length;
  }
  const rest = [...outfield[2], ...outfield[3], ...outfield[4]].sort(byXp);
  for (const p of rest) {
    if (starters.length >= 11) break;
    const t = type(p);
    if (counts[t] >= CAPS[t]) continue;
    starters.push(p);
    counts[t] += 1;
  }

  // ── Last resort: field eleven even if it needs flagged players ───────
  const chosenIds = new Set(starters.map((p) => p.id));
  if (starters.length < 11) {
    for (const p of unfit.sort(byXp)) {
      if (starters.length >= 11) break;
      if (chosenIds.has(p.id)) continue;
      const t = type(p);
      if (t === 1 && counts[1] >= 1) continue;
      if (CAPS[t] && counts[t] >= CAPS[t]) continue;
      starters.push(p);
      counts[t] += 1;
      chosenIds.add(p.id);
    }
  }

  // ── Display order and bench (auto-substitution order) ────────────────
  starters.sort((a, b) => type(a) - type(b) || xp(b) - xp(a));
  const starterIds = new Set(starters.map((p) => p.id));
  const benchKeeper = keepers.find((k) => !starterIds.has(k.id)) || null;
  const benchOutfield = fit
    .filter((p) => !starterIds.has(p.id) && type(p) !== 1)
    .sort(byXp);
  const bench = [...(benchKeeper ? [benchKeeper] : []), ...benchOutfield, ...unfit];

  // ── Captaincy: expected points, easier fixture as tie-break ──────────
  const withFixture = (p) => ({
    player: p,
    fx: fixtureForTeam(p.team, fixturesMap?.get(Number(p.team)), teams),
  });
  const ranked = starters.map(withFixture).sort(
    (a, b) =>
      xp(b.player) - xp(a.player) ||
      (a.fx?.difficulty ?? 3) - (b.fx?.difficulty ?? 3),
  );
  const captain = ranked[0] || null;
  const vice = ranked[1] || null;

  const formation = `${counts[2]}-${counts[3]}-${counts[4]}`;
  const startXp = starters.reduce((sum, p) => sum + xp(p), 0);
  const totalXp = startXp + xp(captain?.player);

  return {
    starters: starters.map(withFixture),
    bench: bench.map(withFixture),
    formation,
    captain,
    vice,
    alternatives: ranked.slice(0, 4),
    startXp,
    totalXp,
    unavailableInSquad: unfit.map(withFixture),
  };
}

/** One-line human rationale for a captaincy pick. */
export function captainReason({ player, fx }) {
  const bits = [`xP ${formatPoints(player.ep_next)}`];
  if (fx) {
    bits.push(`${fx.opponent} (${fx.venue})`);
    bits.push(`difficulty ${fx.difficulty}/5`);
  }
  return bits.join(' · ');
}
