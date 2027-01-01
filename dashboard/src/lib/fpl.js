/**
 * Shared FPL domain helpers for the dashboard: formatting, selectors over the
 * Worker API payloads, small data hooks and the saved-entry store.
 *
 * Everything here is pure (no component imports) so pages stay declarative.
 */
import { useEffect, useState, useSyncExternalStore } from 'react';
import { api } from './api';

// ── Positions ────────────────────────────────────────────────────────────
export const POS = {
  1: { code: 'GK', name: 'Goalkeeper' },
  2: { code: 'DEF', name: 'Defender' },
  3: { code: 'MID', name: 'Midfielder' },
  4: { code: 'FWD', name: 'Forward' },
};
export const POS_ORDER = [1, 2, 3, 4];

/** FPL-style position colours (GK amber, DEF green, MID blue, FWD red). */
export const POS_TONE = { 1: 'bg-amber-100 text-amber-800', 2: 'bg-green-100 text-green-800', 3: 'bg-blue-100 text-blue-800', 4: 'bg-red-100 text-red-800' };

export function elementTypeOf(p) {
  if (!p) return null;
  if (p.element_type != null) return Number(p.element_type);
  const code = String(p.position || '').toUpperCase();
  const found = POS_ORDER.find((t) => POS[t].code === code);
  return found || null;
}

export function posCode(p) {
  const t = elementTypeOf(p);
  return t ? POS[t].code : '—';
}

// ── Formatting ───────────────────────────────────────────────────────────
export const formatPrice = (tenths) => {
  const n = Number(tenths);
  return Number.isFinite(n) ? `£${(n / 10).toFixed(1)}m` : '—';
};

export const formatPoints = (v, decimals = 1) => {
  const n = Number(v);
  return Number.isFinite(n) && v != null && v !== '' ? n.toFixed(decimals) : '—';
};

export const signed = (v, decimals = 1) => {
  const n = Number(v);
  if (!Number.isFinite(n) || v == null || v === '') return '—';
  return `${n > 0 ? '+' : ''}${n.toFixed(decimals)}`;
};

export const fmtPct = (v) => {
  const n = Number(v);
  return Number.isFinite(n) && v != null ? `${n.toFixed(1)}%` : '—';
};

/** "Sat 2 Jan, 18:30" in the visitor's local time. */
export const formatDeadline = (iso) => {
  if (!iso) return '—';
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return '—';
  return d.toLocaleString('en-GB', {
    weekday: 'short',
    day: 'numeric',
    month: 'short',
    hour: '2-digit',
    minute: '2-digit',
  });
};

// ── Fixture difficulty & availability ───────────────────────────────────
export function fdrTone(n) {
  if (n <= 2) return 'success';
  if (n === 3) return 'neutral';
  return 'danger';
}

/**
 * Availability for the next gameweek. FPL leaves the chance fields null for
 * fit players, so null means "no flag" — only an explicit value below 100 makes
 * a player doubtful.
 */
export function availability(p) {
  if (!p) return { label: '—', tone: 'neutral', ok: true };
  const raw = p.chance_of_playing_next_round ?? p.chance_of_playing_this_round;
  const chance = raw == null || raw === '' ? null : Number(raw);
  const pct = chance != null && Number.isFinite(chance) ? chance : null;
  switch (p.status) {
    case 'a':
      if (pct != null && pct < 100) {
        return { label: `Doubtful ${pct}%`, tone: 'warning', ok: false };
      }
      return { label: 'Available', tone: 'success', ok: true };
    case 'd':
      return { label: pct != null ? `Doubtful ${pct}%` : 'Doubtful', tone: 'warning', ok: false };
    case 'i':
      return { label: 'Injured', tone: 'danger', ok: false };
    case 's':
      return { label: 'Suspended', tone: 'danger', ok: false };
    case 'u':
    case 'n':
      return { label: 'Unavailable', tone: 'danger', ok: false };
    default:
      return { label: 'Available', tone: 'success', ok: true };
  }
}

// ── Selectors over API payloads ──────────────────────────────────────────
/**
 * The gameweek a visitor should be planning for: the earliest unfinished event
 * whose deadline is still ahead; after the deadline passes this rolls forward.
 */
export function nextEvent(events = []) {
  const now = Date.now();
  const open = events
    .filter((e) => !e.finished && e.deadline_time && new Date(e.deadline_time).getTime() > now)
    .sort((a, b) => new Date(a.deadline_time) - new Date(b.deadline_time));
  if (open.length) return open[0];
  return events.find((e) => e.is_next) || events.find((e) => e.is_current) || events[events.length - 1] || null;
}

export function indexPlayers(elements = []) {
  const map = new Map();
  for (const p of elements) map.set(Number(p.id), p);
  return map;
}

export function teamMap(teams = []) {
  const map = new Map();
  for (const t of teams) map.set(Number(t.id), t);
  return map;
}

/** teamId → fixture for the given gameweek (a team can have two in a DGW; first is used). */
export function fixturesForEvent(fixtures = [], eventId) {
  const map = new Map();
  if (!eventId) return map;
  for (const f of fixtures) {
    if (Number(f.event) !== Number(eventId)) continue;
    if (!map.has(Number(f.team_h))) map.set(Number(f.team_h), f);
    if (!map.has(Number(f.team_a))) map.set(Number(f.team_a), f);
  }
  return map;
}

/** Fixture view for one team: opponent short name, home/away, FDR. */
export function fixtureForTeam(teamId, fixture, teams) {
  if (!fixture || !teamId) return null;
  const isHome = Number(fixture.team_h) === Number(teamId);
  const opponentId = isHome ? fixture.team_a : fixture.team_h;
  const opponent = teams?.get(Number(opponentId));
  return {
    opponent: opponent?.short_name || opponent?.name || `#${opponentId}`,
    venue: isHome ? 'H' : 'A',
    difficulty: isHome ? fixture.team_h_difficulty : fixture.team_a_difficulty,
    kickoff: fixture.kickoff_time,
  };
}

export const squadValue = (playerEls = []) =>
  playerEls.reduce((sum, p) => sum + (Number(p.now_cost) || 0), 0) / 10;

/** Squad grouped GK → DEF → MID → FWD, highest xP first inside each group. */
export function groupedSquad(playerEls = []) {
  const sorted = [...playerEls].sort(
    (a, b) => (elementTypeOf(a) || 9) - (elementTypeOf(b) || 9) || (Number(b.ep_next) || 0) - (Number(a.ep_next) || 0),
  );
  const groups = [];
  let current = null;
  for (const p of sorted) {
    const t = elementTypeOf(p);
    if (!current || current.type !== t) {
      current = { type: t, players: [] };
      groups.push(current);
    }
    current.players.push(p);
  }
  return groups;
}

// ── Data hooks (module-level cache: the bootstrap payload is ~2 MB) ──────
const cache = new Map();
function cached(key, loader) {
  if (!cache.has(key)) {
    const promise = loader().catch((err) => {
      cache.delete(key); // allow a retry on the next mount
      throw err;
    });
    cache.set(key, promise);
  }
  return cache.get(key);
}

function useCached(key, loader) {
  const [state, setState] = useState({ data: null, loading: true, error: null });
  useEffect(() => {
    let cancelled = false;
    cached(key, loader)
      .then((data) => !cancelled && setState({ data, loading: false, error: null }))
      .catch((error) => !cancelled && setState({ data: null, loading: false, error }));
    return () => {
      cancelled = true;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [key]);
  return state;
}

export const useBootstrap = () => useCached('bootstrap', () => api.bootstrap());
export const useFixtures = () => useCached('fixtures', () => api.fixtures());

export function useEntry(entryId) {
  const [state, setState] = useState({ entry: null, loading: Boolean(entryId), error: null });
  useEffect(() => {
    if (!entryId) {
      setState({ entry: null, loading: false, error: null });
      return;
    }
    let cancelled = false;
    setState({ entry: null, loading: true, error: null });
    api
      .entry(entryId)
      .then((entry) => !cancelled && setState({ entry, loading: false, error: null }))
      .catch((error) => !cancelled && setState({ entry: null, loading: false, error }));
    return () => {
      cancelled = true;
    };
  }, [entryId]);
  return state;
}

/** Milliseconds until `iso`, refreshed every second (never below 0). */
export function useCountdown(iso) {
  const [now, setNow] = useState(() => Date.now());
  useEffect(() => {
    if (!iso) return undefined;
    setNow(Date.now());
    const id = setInterval(() => setNow(Date.now()), 1000);
    return () => clearInterval(id);
  }, [iso]);
  if (!iso) return null;
  const target = new Date(iso).getTime();
  if (Number.isNaN(target)) return null;
  return Math.max(0, target - now);
}

export function splitCountdown(ms) {
  if (ms == null) return null;
  const total = Math.floor(ms / 1000);
  return {
    days: Math.floor(total / 86400),
    hours: Math.floor((total % 86400) / 3600),
    minutes: Math.floor((total % 3600) / 60),
    seconds: total % 60,
  };
}

export function formatCountdown(ms) {
  const p = splitCountdown(ms);
  if (!p) return '—';
  const pad = (n) => String(n).padStart(2, '0');
  return p.days > 0 ? `${p.days}d ${pad(p.hours)}:${pad(p.minutes)}:${pad(p.seconds)}` : `${pad(p.hours)}:${pad(p.minutes)}:${pad(p.seconds)}`;
}

// ── Saved entry store (localStorage + subscribers) ──────────────────────
const ENTRY_KEY = 'fplbot:lastEntryId';
const listeners = new Set();

export function getSavedEntryId() {
  try {
    const raw = window.localStorage.getItem(ENTRY_KEY);
    const n = raw ? parseInt(raw, 10) : NaN;
    return Number.isFinite(n) && n > 0 ? n : null;
  } catch {
    return null; // private mode / storage disabled
  }
}

export function setSavedEntryId(id) {
  try {
    const n = parseInt(id, 10);
    if (Number.isFinite(n) && n > 0) window.localStorage.setItem(ENTRY_KEY, String(n));
  } catch {
    /* non-fatal */
  }
  listeners.forEach((l) => l());
}

export function clearSavedEntryId() {
  try {
    window.localStorage.removeItem(ENTRY_KEY);
  } catch {
    /* non-fatal */
  }
  listeners.forEach((l) => l());
}

export function useSavedEntryId() {
  return useSyncExternalStore(
    (cb) => {
      listeners.add(cb);
      const onStorage = () => cb();
      window.addEventListener('storage', onStorage);
      return () => {
        listeners.delete(cb);
        window.removeEventListener('storage', onStorage);
      };
    },
    getSavedEntryId,
    () => null,
  );
}
