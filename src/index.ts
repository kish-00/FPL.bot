export interface Env {
  // Optional KV namespace. When bound, cache + plan + run state persist across
  // Worker isolates and cold starts. Falls back to in-memory Maps when unbound.
  FPL_KV?: KVNamespace;
}

// ── normalize FPL bootstrap elements: add position/team_name, coerce numerics ──
function normalizeElements(bootstrap: Record<string, unknown>): unknown[] {
  const elementTypesMap: Record<string, string> = {
    "1": "GK", "2": "DEF", "3": "MID", "4": "FWD",
  };
  const teamsMap: Record<string, string> = {
    "1": "Arsenal", "2": "Aston Villa", "3": "Bournemouth",
    "4": "Brighton", "5": "Chelsea", "6": "Crystal Palace",
    "7": "Everton", "8": "Fulham", "9": "Ipswich Town",
    "10": "Leeds United", "11": "Leicester City", "12": "Liverpool",
    "13": "Manchester City", "14": "Manchester United", "15": "Newcastle United",
    "16": "Norwich City", "17": "Southampton", "18": "Tottenham Hotspur",
    "19": "Watford", "20": "West Ham United",
  };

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
  chip?: string | null;
  captain?: string | null;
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
          "Access-Control-Allow-Headers": "Content-Type",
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
  return corsJson(normalizeElements(data));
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
  await setCached(env, "price_snapshot", JSON.stringify(snapshot), CACHE_TTL);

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
  if (typeof raw === "string") {
    try {
      return corsJson(JSON.parse(raw));
    } catch {
      return corsJson({ error: "stored plan is corrupt" }, 500);
    }
  }
  return corsJson(raw);
}

async function handlePostPlan(request: Request, env: Env): Promise<Response> {
  let body: unknown;
  try {
    body = await request.json();
  } catch {
    return corsJson({ error: "invalid JSON body" }, 400);
  }
  await setPlan(env, body as PlanData);
  return corsJson({ ok: true, stored: true });
}

async function handlePostRun(request: Request, env: Env): Promise<Response> {
  let body: unknown;
  try {
    body = await request.json();
  } catch {
    body = {};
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
