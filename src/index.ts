export interface Env {
  // Optional KV namespace. When bound, cache + plan + run state persist across
  // Worker isolates and cold starts. Falls back to in-memory Maps when unbound.
  FPL_KV?: KVNamespace;
  // Optional shared secret for write endpoints (/api/plan).
  // When set, clients must send Authorization: Bearer <token>.
  FPLBOT_API_TOKEN?: string;
}

// ── normalize FPL bootstrap elements: add position/team_name, coerce numerics ──
function normalizeElements(bootstrap: Record<string, unknown>): unknown[] {
  const elementTypesMap: Record<string, string> = {
    "1": "GK", "2": "DEF", "3": "MID", "4": "FWD",
  };
  // Build team id -> name from the bootstrap itself instead of a hardcoded,
  // stale map (promoted/relegated clubs would otherwise be mislabeled).
  const teamsRaw = bootstrap.teams || [];
  const teamsMap: Record<string, string> = {};
  if (Array.isArray(teamsRaw)) {
    for (const t of teamsRaw) {
      if (typeof t === "object" && t !== null) {
        const tt = t as Record<string, unknown>;
        if (tt.id != null) teamsMap[String(tt.id)] = String(tt.name || "Unknown");
      }
    }
  }

  return (bootstrap.elements || []).map((el: unknown) => {
    if (typeof el !== "object" || el === null) return el;
    const e = el as Record<string, unknown>;
    const etId = String(e.element_type || "1");
    const teamId = String(e.team || "1");
    const nowCost = e.now_cost != null ? Number(e.now_cost) : 0;
    return {
      ...e,
      position: elementTypesMap[etId] || "FWD",
      team_name: teamsMap[teamId] || "Unknown",
      ep_next: Number(e.ep_next) || 0,
      form: Number(e.form) || 0,
      selected_by_percent: Number(e.selected_by_percent) || 0,
      points_per_game: Number(e.points_per_game) || 0,
      price: nowCost / 10,
    };
  }) as unknown[];
}

const FPL_API_BASE = "https://fantasy.premierleague.com/api";
const CACHE_TTL = 3600; // 1 hour
const DEFAULT_PLAN_KEY = "agent_plan";

// ── Cache: KV when bound, in-memory otherwise ───────────────────────────

const memoryCache = new Map<string, { data: string; expiry: number }>();

async function getCached(env: Env, key: string): Promise<string | null> {
  if (env.FPL_KV) {
    return env.FPL_KV.get(key);
  }
  const entry = memoryCache.get(key);
  if (!entry) return null;
  if (Date.now() > entry.expiry) {
    memoryCache.delete(key);
    return null;
  }
  return entry.data;
}

async function setCached(env: Env, key: string, value: string, ttlSeconds: number): Promise<void> {
  if (env.FPL_KV) {
    await env.FPL_KV.put(key, value, { expirationTtl: Math.max(60, ttlSeconds) });
    return;
  }
  memoryCache.set(key, { data: value, expiry: Date.now() + ttlSeconds * 1000 });
}

async function fetchWithCache<T>(
  env: Env,
  key: string,
  url: string,
  ttlSeconds: number = CACHE_TTL
): Promise<T> {
  const cached = await getCached(env, key);
  if (cached) {
    try {
      return JSON.parse(cached) as T;
    } catch {
      // stale/corrupt cache, refetch
    }
  }
  const resp = await fetch(url);
  if (!resp.ok) {
    throw new Error(`Fetch failed: ${resp.status} ${resp.statusText}`);
  }
  const data = await resp.json();
  await setCached(env, key, JSON.stringify(data), ttlSeconds);
  return data as T;
}

// ── Plan/run storage: KV when bound, in-memory otherwise ────────────────

interface PlanData {
  gameweek?: number;
  chip?: string | null | Record<string, unknown>;
  captain?: string | null | Record<string, unknown>;
  transfers?: any[];
  rationale_summary?: string;
  [key: string]: unknown;
}

const planStorage = new Map<string, PlanData>();

async function getPlan(env: Env): Promise<PlanData | string | null> {
  if (env.FPL_KV) {
    return env.FPL_KV.get(DEFAULT_PLAN_KEY);
  }
  return planStorage.get(DEFAULT_PLAN_KEY) ?? null;
}

async function setPlan(env: Env, plan: PlanData): Promise<void> {
  if (env.FPL_KV) {
    await env.FPL_KV.put(DEFAULT_PLAN_KEY, JSON.stringify(plan));
    return;
  }
  planStorage.set(DEFAULT_PLAN_KEY, plan);
}

// ── Scheduled trigger ──────────────────────────────────────────────────

export default {
  async scheduled(controller: ScheduledController, env: Env, ctx: ExecutionContext): Promise<void> {
    ctx.waitUntil(refreshFplData(env));
  },

  // ── HTTP handlers ────────────────────────────────────────────────────

  async fetch(request: Request, env: Env): Promise<Response> {
    const url = new URL(request.url);
    const path = url.pathname;

    // CORS preflight
    if (request.method === "OPTIONS") {
      return new Response(null, {
        headers: {
          "Access-Control-Allow-Origin": "*",
          "Access-Control-Allow-Methods": "GET, POST, OPTIONS",
          "Access-Control-Allow-Headers": "Content-Type, Authorization",
        },
      });
    }

    // API routes
    if (path === "/api/bootstrap") {
      return handleBootstrap(env);
    }
    if (path === "/api/players") {
      return handlePlayers(env);
    }
    if (path === "/api/fixtures") {
      return handleFixtures(env);
    }
    if (path === "/api/gameweeks") {
      return handleGameweeks(env);
    }
    if (path === "/api/price-changes") {
      return handlePriceChanges(env);
    }
    if (path === "/api/health") {
      return corsJson({ status: "ok", ts: Date.now(), kv: Boolean(env.FPL_KV) });
    }

    // Agent plan API
    if (path === "/api/plan") {
      if (request.method === "GET") {
        return handleGetPlan(env);
      }
      if (request.method === "POST") {
        return handlePostPlan(request, env);
      }
    }
    const entryMatch = path.match(/^\/api\/entry\/([^/]+)$/);
    if (entryMatch && request.method === "GET") {
      return handleGetEntry(entryMatch[1], env, url);
    }

    return new Response(JSON.stringify({ error: "not found" }), {
      status: 404,
      headers: { "Content-Type": "application/json", "Access-Control-Allow-Origin": "*" },
    });
  },
};

// ── Route handlers ─────────────────────────────────────────────────────

async function handleBootstrap(env: Env): Promise<Response> {
  const data = await fetchWithCache<Record<string, unknown>>(
    env,
    "bootstrap",
    `${FPL_API_BASE}/bootstrap-static/`,
    CACHE_TTL
  );
  const normalized = normalizeElements(data);
  return corsJson({
    ...data,
    elements: normalized,
  });
}

async function handlePlayers(env: Env): Promise<Response> {
  const bootstrap = await fetchWithCache<Record<string, unknown>>(
    env,
    "bootstrap",
    `${FPL_API_BASE}/bootstrap-static/`,
    CACHE_TTL
  );
  return corsJson(normalizeElements(bootstrap));
}

async function handleFixtures(env: Env): Promise<Response> {
  const data = await fetchWithCache<unknown>(
    env,
    "fixtures",
    `${FPL_API_BASE}/fixtures/`,
    CACHE_TTL
  );
  return corsJson(data);
}

async function handleGameweeks(env: Env): Promise<Response> {
  const bootstrap = await fetchWithCache<Record<string, unknown>>(
    env,
    "bootstrap",
    `${FPL_API_BASE}/bootstrap-static/`,
    CACHE_TTL
  );
  const rawEvents = bootstrap.events || [];
  // Mark finished status and filter out previous GWs (only keep not-finished)
  const events = rawEvents.map((gw: unknown) => {
    if (typeof gw !== "object" || gw === null) return gw;
    const g = gw as Record<string, unknown>;
    return {
      ...g,
      finished: g.finished !== undefined ? Boolean(g.finished) : false,
      is_previous: g.is_previous !== undefined ? Boolean(g.is_previous) : false,
    };
  }).filter((gw: unknown) => {
    if (typeof gw !== "object" || gw === null) return true;
    const g = gw as Record<string, unknown>;
    return !g.finished || !g.is_previous;
  }) as unknown[];
  return corsJson(events);
}

async function handlePriceChanges(env: Env): Promise<Response> {
  // Use normalizeElements so position/team_name/price are available
  const current = await fetchWithCache<Record<string, unknown>>(
    env,
    "bootstrap",
    `${FPL_API_BASE}/bootstrap-static/`,
    CACHE_TTL
  );
  const normalized = normalizeElements(current as unknown as Record<string, unknown>);
  const currentElements: unknown[] = normalized;

  // FPL provides cost_change_event / cost_change_start directly (tenths of £1m).
  // Compute risers/fallers from these fields instead of a snapshot comparison
  // that self-destructs when caches align (first call has no previous snapshot;
  // subsequent calls within the bootstrap cache TTL compare identical data).
  const risers: Array<{ id: number; web_name: string; old_cost: number; new_cost: number; change: number }> = [];
  const fallers: Array<{ id: number; web_name: string; old_cost: number; new_cost: number; change: number }> = [];

  for (const el of currentElements) {
    if (typeof el !== "object" || el === null) continue;
    const e = el as Record<string, unknown>;
    const changeEvent = Number(e.cost_change_event || 0);
    const changeStart = Number(e.cost_change_start || 0);
    if (changeEvent === 0 && changeStart === 0) continue;
    const entry = {
      id: Number(e.id),
      web_name: String(e.web_name || "Unknown"),
      old_cost: (Number(e.now_cost || 0) - changeEvent - changeStart) / 10,
      new_cost: (Number(e.now_cost || 0)) / 10,
      change: (changeEvent + changeStart) / 10,
    };
    if (changeEvent > 0 || changeStart > 0) risers.push(entry);
    if (changeEvent < 0 || changeStart < 0) fallers.push(entry);
  }

  risers.sort((a, b) => b.change - a.change);
  fallers.sort((a, b) => a.change - b.change);

  return corsJson({
    risers,
    fallers,
    count: risers.length + fallers.length,
    risers_count: risers.length,
    fallers_count: fallers.length,
  });
}

// ── Agent plan API ─────────────────────────────────────────────────────

async function handleGetPlan(env: Env): Promise<Response> {
  const raw = await getPlan(env);
  if (!raw) {
    return corsJson({ error: "no plan published yet", plan: null }, 404);
  }
  let plan: Record<string, unknown>;
  if (typeof raw === "string") {
    try {
      plan = JSON.parse(raw);
    } catch {
      return corsJson({ error: "stored plan is corrupt" }, 500);
    }
  } else {
    plan = raw as Record<string, unknown>;
  }
  // Honesty layer: annotate the served plan with session availability and
  // staleness so the UI never presents a stale public-data placeholder as a
  // current personalised plan.
  const sessionAvailable = false; // Worker holds no FPL auth cookies; plan is public-data only.
  let stale = false;
  let currentGameweek: number | null = null;
  try {
    const bootstrapRaw = await fetchWithCache<Record<string, unknown>>(
      env,
      "bootstrap",
      `${FPL_API_BASE}/bootstrap-static/`,
      CACHE_TTL,
    );
    const events = (bootstrapRaw.events || []) as Array<Record<string, unknown>>;
    for (const ev of events) {
      if (ev.is_current === true) {
        currentGameweek = Number(ev.id);
        break;
      }
    }
    // If no event is marked current (edge case), fall back to the next one.
    if (currentGameweek === null) {
      for (const ev of events) {
        if (ev.is_next === true) {
          currentGameweek = Number(ev.id);
          break;
        }
      }
    }
    const planGw = plan.gameweek != null ? Number(plan.gameweek) : null;
    if (currentGameweek !== null && planGw != null && planGw !== currentGameweek) {
      stale = true;
    }
  } catch {
    // Bootstrap unavailable — cannot determine staleness; serve plan as-is.
  }
  plan.session_available = sessionAvailable;
  plan.stale = stale;
  if (currentGameweek !== null) plan.current_gameweek = currentGameweek;
  if (!("chips_remaining" in plan)) plan.chips_remaining = [];
  return corsJson(plan);
}

async function handlePostPlan(request: Request, env: Env): Promise<Response> {
  // Optional shared-secret validation — if FPLBOT_API_TOKEN is set,
  // require it in the Authorization header.
  const expectedToken = env.FPLBOT_API_TOKEN;
  const authHeader = request.headers.get("Authorization") || "";
  if (expectedToken && authHeader !== `Bearer ${expectedToken}`) {
    return corsJson({ error: "unauthorized" }, 401);
  }
  let body: unknown;
  try {
    body = await request.json();
  } catch {
    return corsJson({ error: "invalid JSON body" }, 400);
  }
  // Validate plan shape (required keys). chips_remaining defaults to []
  // for backward compatibility with older publishers that omit it.
  const requiredPlanKeys = [
    "gameweek",
    "transfers",
    "captain",
    "chip",
    "rationale_summary",
  ];
  let ok = true;
  if (typeof body === "object" && body !== null) {
    const plan = body as Record<string, unknown>;
    for (const key of requiredPlanKeys) {
      if (!(key in plan)) {
        ok = false;
        break;
      }
    }
  } else {
    ok = false;
  }
  if (!ok) {
    return corsJson({ error: "invalid plan shape" }, 400);
  }
  // Defense in depth: never store an idempotent-skip placeholder as the
  // live plan — a skip must never overwrite a substantive published plan.
  const plan = body as Record<string, unknown>;
  if (!("chips_remaining" in plan)) {
    plan.chips_remaining = [];
  }
  const rationale = String(plan.rationale_summary || "");
  if (/idempotent skip/i.test(rationale)) {
    return corsJson({ error: "refusing to publish an idempotent skip" }, 400);
  }
  await setPlan(env, body as PlanData);
  return corsJson({ ok: true, stored: true });
}

async function handleGetEntry(entryId: string, env: Env, requestUrl: URL): Promise<Response> {
  // Public proxy for FPL entry endpoints. These require no authentication
  // cookies (unlike /my-team/{id}/), so the Worker can serve anonymous
  // visitors. This activates the Entry / personal-advice path for everyone.
  //   GET /entry/{id}/            -> entry info (player_name, name, ...)
  //   GET /entry/{id}/history/    -> history (bank, free_transfers, ...)
  //   GET /entry/{id}/event/{gw}/picks/ -> picks for a gameweek
  const gwParam = requestUrl.searchParams.get("gw");

  // ── 1. Entry info (public, no auth) ──────────────────────────────
  let entry: Record<string, unknown>;
  try {
    entry = await fetchWithCache<Record<string, unknown>>(
      env,
      `entry:${entryId}`,
      `${FPL_API_BASE}/entry/${entryId}/`,
      CACHE_TTL
    );
  } catch {
    return corsJson({ error: `FPL entry ${entryId} not found` }, 404);
  }

  // ── 2. History for bank / free transfers (public, no auth) ───────
  let bank: number | null = null;
  let freeTransfers = 1;
  let historyOk = false;
  try {
    const history = await fetchWithCache<Record<string, unknown>>(
      env,
      `entry-history:${entryId}`,
      `${FPL_API_BASE}/entry/${entryId}/history/`,
      CACHE_TTL
    );
    historyOk = true;
    const current = Array.isArray(history.current) ? history.current : [];
    const latest = current.length ? current[current.length - 1] : null;
    if (latest && typeof latest === "object") {
      bank = Number((latest as Record<string, unknown>).bank ?? 0) / 10;
      // /entry/{id}/history/ does NOT expose free_transfers, so reading
      // latest.free_transfers always fell back to 1. Derive a conservative
      // FLOOR from transfers made this gameweek (1 free per GW, max 2
      // rollover). This never overstates the true value but can understate
      // banked free transfers — treat as a lower bound, not authoritative
      // (mirrored in fplbot/data/public_picks.py).
      const eventTransfers = Number((latest as Record<string, unknown>).event_transfers ?? 0) || 0;
      freeTransfers = Math.max(0, Math.min(2, 1 - eventTransfers));
    }
  } catch {
    // History fetch failed — bank cannot be determined; fail loud below.
  }
  if (!historyOk || bank === null) {
    return corsJson(
      { error: `Cannot resolve bank for entry ${entryId}: entry history unavailable` },
      502,
    );
  }

  // ── 3. Gameweek for picks ────────────────────────────────────────
  // Prefer an explicit ?gw=, then the entry's current gameweek, then the
  // next upcoming gameweek from bootstrap.
  let gameweek = gwParam ? parseInt(gwParam, 10) : NaN;
  if (!(gameweek >= 1)) {
    const ce = entry.current_event;
    if (typeof ce === "number" && ce >= 1) {
      gameweek = ce;
    } else {
      try {
        const bootstrap = await fetchWithCache<Record<string, unknown>>(
          env,
          "bootstrap",
          `${FPL_API_BASE}/bootstrap-static/`,
          CACHE_TTL
        );
        const events = Array.isArray(bootstrap.events) ? bootstrap.events : [];
        const next = events.find(
          (gw: unknown) =>
            typeof gw === "object" && gw !== null && (gw as Record<string, unknown>).is_next
        );
        if (next && typeof next === "object") {
          gameweek = Number((next as Record<string, unknown>).id);
        }
      } catch {
        // ignore; picks will be skipped
      }
    }
  }

  // ── 4. Picks for the gameweek (public, no auth) ──────────────────
  let picks_gw = gameweek;
  let picks: Array<{ element: number; position: number }> = [];

  const fetchPicks = async (
    gw: number
  ): Promise<Array<{ element: number; position: number }>> => {
    try {
      const picksData = await fetchWithCache<Record<string, unknown>>(
        env,
        `entry-picks:${entryId}:${gw}`,
        `${FPL_API_BASE}/entry/${entryId}/event/${gw}/picks/`,
        CACHE_TTL
      );
      const out: Array<{ element: number; position: number }> = [];
      const rawPicks = Array.isArray(picksData.picks) ? picksData.picks : [];
      for (const p of rawPicks) {
        if (typeof p === "object" && p !== null) {
          out.push({
            element: Number((p as Record<string, unknown>).element) || 0,
            position: Number((p as Record<string, unknown>).position) || 0,
          });
        }
      }
      return out;
    } catch {
      // Non-fatal: picks unavailable for this GW.
      return [];
    }
  };

  if (Number.isFinite(gameweek)) {
    picks = await fetchPicks(gameweek);
  }

  // Fall back to the entry's current event (latest completed GW) when the
  // target GW has no picks yet (pre-deadline planning).
  if (picks.length === 0 && Number.isFinite(gameweek)) {
    const ce = entry.current_event;
    if (typeof ce === "number" && ce !== gameweek) {
      const fallback = await fetchPicks(ce);
      if (fallback.length > 0) {
        picks = fallback;
        picks_gw = ce;
      }
    }
  }

  // ── Pending transfer replay (mirrors public_picks.py:144-174) ──
  // Pending transfers already replayed consume free transfers 1-for-1, so a
  // manager who already made a pre-deadline move isn't advised a "free"
  // transfer that will actually cost −4. Replay only applies on the fallback
  // path (picks_gw != gameweek), when target-GW picks haven't been made yet.
  let pending_applied = 0;
  if (Number.isFinite(gameweek) && picks_gw !== gameweek) {
    try {
      const transfers = await fetchWithCache<Record<string, unknown>>(
        env,
        `entry-transfers:${entryId}`,
        `${FPL_API_BASE}/entry/${entryId}/transfers/`,
        CACHE_TTL
      );
      const current = Array.isArray(transfers.current) ? transfers.current : [];
      const pending = current.filter((t: unknown) => {
        if (typeof t !== "object" || t === null) return false;
        const tt = t as Record<string, unknown>;
        return Boolean(tt.element_in) && Boolean(tt.element_out) && Number(tt.event) === gameweek;
      });
      const pickedIds = new Set(picks.map((p) => p.element));
      for (const t of pending) {
        const tt = t as Record<string, unknown>;
        const out_id = Number(tt.element_out);
        const in_id = Number(tt.element_in);
        let applied = false;
        if (pickedIds.has(out_id)) {
          pickedIds.delete(out_id);
          picks = picks.filter((p) => p.element !== out_id);
          applied = true;
        }
        if (!pickedIds.has(in_id)) {
          pickedIds.add(in_id);
          picks.push({ element: in_id, position: 0 });
          applied = true;
        }
        if (applied) pending_applied += 1;
      }
    } catch {
      console.warn(
        `Pending transfers for GW ${gameweek} unavailable — skipping transfer replay`
      );
    }
  }

  // Pending transfers consumed free transfers 1-for-1.
  freeTransfers = Math.max(0, freeTransfers - pending_applied);

  const firstName = String(entry.player_first_name || "");
  const lastName = String(entry.player_last_name || "");
  return corsJson({
    entry_id: parseInt(entryId, 10),
    name: entry.name || "Unknown",
    player_name: (firstName || lastName ? `${firstName} ${lastName}`.trim() : "Unknown"),
    squad_size: picks.length,
    bank,
    free_transfers: freeTransfers,
    picks,
  });
}

// ── Data refresh jobs ──────────────────────────────────────────────────

async function refreshFplData(env: Env): Promise<void> {
  console.log("[FPL] Refreshing bootstrap data...");
  await fetchWithCache<Record<string, unknown>>(
    env,
    "bootstrap",
    `${FPL_API_BASE}/bootstrap-static/`,
    CACHE_TTL
  );

  console.log("[FPL] Refreshing fixtures...");
  await fetchWithCache<unknown>(
    env,
    "fixtures",
    `${FPL_API_BASE}/fixtures/`,
    CACHE_TTL
  );

  console.log("[FPL] Data refresh complete");
}

// ── Helpers ────────────────────────────────────────────────────────────

function corsJson(data: unknown, status = 200): Response {
  return new Response(JSON.stringify(data), {
    status,
    headers: {
      "Content-Type": "application/json",
      "Access-Control-Allow-Origin": "*",
      "Cache-Control": "no-store",
    },
  });
}
