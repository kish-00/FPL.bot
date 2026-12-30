export interface Env {
  // Optional KV namespace. When bound, cache + plan + run state persist across
  // Worker isolates and cold starts. Falls back to in-memory Maps when unbound.
  FPL_KV?: KVNamespace;
  // Optional shared secret for write endpoints (/api/plan, /api/run).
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

interface RunRecord {
  id: string;
  status: string;
  createdAt: number;
  request: unknown;
}

const planStorage = new Map<string, PlanData>();
const runStorage = new Map<string, RunRecord>();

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

async function getRun(env: Env, runId: string): Promise<RunRecord | string | null> {
  if (env.FPL_KV) {
    return env.FPL_KV.get(`run:${runId}`);
  }
  return runStorage.get(runId) ?? null;
}

async function setRun(env: Env, record: RunRecord): Promise<void> {
  if (env.FPL_KV) {
    await env.FPL_KV.put(`run:${record.id}`, JSON.stringify(record), {
      expirationTtl: 86400,
    });
    return;
  }
  runStorage.set(record.id, record);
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
    if (path === "/api/xg") {
      return handleXg(env);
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
    const runMatch = path.match(/^\/api\/run\/([^/]+)$/);
    if (runMatch && request.method === "GET") {
      return handleGetRun(runMatch[1], env);
    }
    if (path === "/api/run" && request.method === "POST") {
      return handlePostRun(request, env);
    }
    const entryMatch = path.match(/^\/api\/entry\/([^/]+)$/);
    if (entryMatch && request.method === "GET") {
      return handleGetEntry(entryMatch[1], env);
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

  const prevRaw = await getCached(env, "price_snapshot");
  const changes: Array<{
    id: number;
    web_name: string;
    old_cost: number;
    new_cost: number;
    change: number;
  }> = [];

  if (prevRaw) {
    try {
      const prev = JSON.parse(prevRaw) as Array<{
        id: number;
        now_cost: number;
        web_name: string;
      }>;
      const prevMap = new Map(prev.map((p) => [p.id, p]));

      for (const el of currentElements) {
        if (typeof el === "object" && el !== null && "now_cost" in el && "id" in el && "web_name" in el) {
          const prevEl = prevMap.get(el.id);
          if (prevEl && prevEl.now_cost !== el.now_cost) {
            changes.push({
              id: el.id,
              web_name: el.web_name,
              old_cost: (prevEl.now_cost || 0) / 10,
              new_cost: (el.now_cost || 0) / 10,
              change: ((el.now_cost || 0) - (prevEl.now_cost || 0)) / 10,
            });
          }
        }
      }
    } catch {
      // corrupt previous snapshot, skip
    }
  }

  const snapshot = currentElements.map((e: any) => ({
    id: e.id,
    now_cost: e.now_cost,
    web_name: e.web_name,
    position: e.position,
    team_name: e.team_name,
    price: e.price,
  }));
  await setCached(env, "price_snapshot", JSON.stringify(snapshot), 86400);

  return corsJson({ changes, count: changes.length });
}

async function handleXg(env: Env): Promise<Response> {
  const data = await fetchWithCache<unknown>(
    env,
    "understat",
    "https://understat.com/api/v1/players",
    CACHE_TTL * 24
  );
  return corsJson(data);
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
  // Validate plan shape (required keys).
  const requiredPlanKeys = ["gameweek", "transfers", "captain", "chip", "rationale_summary"];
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
  const rationale = String(plan.rationale_summary || "");
  if (/idempotent skip/i.test(rationale)) {
    return corsJson({ error: "refusing to publish an idempotent skip" }, 400);
  }
  await setPlan(env, body as PlanData);
  return corsJson({ ok: true, stored: true });
}

async function handlePostRun(request: Request, env: Env): Promise<Response> {
  // /api/run is a public request trigger (no secret required). The sensitive
  // publish endpoint (/api/plan) is the one protected by FPLBOT_API_TOKEN.
  let body: unknown;
  try {
    body = await request.json();
  } catch {
    return corsJson({ error: "invalid JSON body" }, 400);
  }
  // Validate run shape (required keys). entryId is optional (run can be
  // triggered without an entry id).
  const requiredRunKeys = ["source"];
  let ok = true;
  if (typeof body === "object" && body !== null) {
    const run = body as Record<string, unknown>;
    for (const key of requiredRunKeys) {
      if (!(key in run)) {
        ok = false;
        break;
      }
    }
  } else {
    ok = false;
  }
  if (!ok) {
    return corsJson({ error: "invalid run shape" }, 400);
  }
  const runId = `run-${Date.now()}`;
  const record: RunRecord = {
    id: runId,
    status: "queued",
    createdAt: Date.now(),
    request: body,
  };
  await setRun(env, record);
  return corsJson({ ok: true, runId, status: "queued" }, 202);
}

async function handleGetRun(runId: string, env: Env): Promise<Response> {
  const raw = await getRun(env, runId);
  if (!raw) {
    return corsJson({ error: "run not found" }, 404);
  }
  if (typeof raw === "string") {
    try {
      return corsJson(JSON.parse(raw));
    } catch {
      return corsJson({ error: "stored run is corrupt" }, 500);
    }
  }
  return corsJson(raw);
}

async function handleGetEntry(entryId: string, env: Env): Promise<Response> {
  // Public proxy for /my-team/{entry_id}/. Requires FPL authentication cookies
  // which the Worker does not hold; returns 401 without them. This endpoint
  // is ready for session-aware proxying once auth cookies are stored in KV.
  try {
    const resp = await fetch(`${FPL_API_BASE}/my-team/${entryId}/`, {
      headers: { Accept: "application/json" },
    });
    if (!resp.ok) {
      return corsJson(
        { error: `FPL /my-team/ returned ${resp.status}` },
        resp.status === 401 || resp.status === 403 ? 401 : 502
      );
    }
    const data = await resp.json();
    const picks = data.picks || [];
    const entryHistory = data.entry_history || {};
    return corsJson({
      entry_id: parseInt(entryId, 10),
      player_name: data.player_name || "Unknown",
      squad_size: picks.length,
      bank: (entryHistory.bank || data.bank || 0) / 10,
      free_transfers: entryHistory.free_transfers || data.free_transfers || 1,
      picks: picks.map((p: any) => ({ element: p.element, position: p.position })),
    });
  } catch {
    return corsJson({ error: "failed to fetch entry data" }, 502);
  }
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
