export interface Env {
  // KV namespace configured in production Cloudflare dashboard
  // Local/dev uses in-memory storage below
}

const FPL_API_BASE = "https://fantasy.premierleague.com/api";
const CACHE_TTL = 3600; // 1 hour

// ── In-memory cache (replaces KV for dev/local) ────────────────────────

const memoryCache = new Map<string, { data: string; expiry: number }>();

async function getCached(key: string): Promise<string | null> {
  const entry = memoryCache.get(key);
  if (!entry) return null;
  if (Date.now() > entry.expiry) {
    memoryCache.delete(key);
    return null;
  }
  return entry.data;
}

async function setCached(key: string, value: string, ttlSeconds: number): Promise<void> {
  memoryCache.set(key, { data: value, expiry: Date.now() + ttlSeconds * 1000 });
}

async function fetchWithCache<T>(
  key: string,
  url: string,
  ttlSeconds: number = CACHE_TTL
): Promise<T> {
  const cached = await getCached(key);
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
  await setCached(key, JSON.stringify(data), ttlSeconds);
  return data as T;
}

// ── In-memory plan/run storage (replaces KV agent_plan) ───────────────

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

const DEFAULT_PLAN_KEY = "agent_plan";

// ── Scheduled trigger ──────────────────────────────────────────────────

export default {
  async scheduled(controller: ScheduledController, env: Env, ctx: ExecutionContext): Promise<void> {
    const cron = controller.cron;

    if (cron.includes("*/6")) {
      ctx.waitUntil(refreshFplData());
    } else if (cron.includes("18 * * 4")) {
      ctx.waitUntil(refreshFplData());
    } else if (cron.includes("10 * * 6")) {
      ctx.waitUntil(refreshFplData());
    }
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
          "Access-Control-Allow-Methods": "GET, OPTIONS",
          "Access-Control-Allow-Headers": "Content-Type",
        },
      });
    }

    // API routes
    if (path === "/api/bootstrap") {
      return handleBootstrap();
    }
    if (path === "/api/players") {
      return handlePlayers();
    }
    if (path === "/api/fixtures") {
      return handleFixtures();
    }
    if (path === "/api/gameweeks") {
      return handleGameweeks();
    }
    if (path === "/api/price-changes") {
      return handlePriceChanges();
    }
    if (path === "/api/xg") {
      return handleXg();
    }
    if (path === "/api/health") {
      return new Response(JSON.stringify({ status: "ok", ts: Date.now() }), {
        headers: { "Content-Type": "application/json" },
      });
    }

    // Agent plan API
    if (path === "/api/plan") {
      if (request.method === "GET") {
        return handleGetPlan();
      }
      if (request.method === "POST") {
        return handlePostPlan(request);
      }
    }
    const runMatch = path.match(/^\/api\/run\/([^/]+)$/);
    if (runMatch && request.method === "GET") {
      return handleGetRun(runMatch[1]);
    }
    if (path === "/api/run" && request.method === "POST") {
      return handlePostRun(request);
    }

    return new Response(JSON.stringify({ error: "not found" }), {
      status: 404,
      headers: { "Content-Type": "application/json" },
    });
  },
};

// ── Route handlers ─────────────────────────────────────────────────────

async function handleBootstrap(): Promise<Response> {
  const data = await fetchWithCache<Record<string, unknown>>(
    "bootstrap",
    `${FPL_API_BASE}/bootstrap-static/`,
    CACHE_TTL
  );
  return corsJson(data);
}

async function handlePlayers(): Promise<Response> {
  const bootstrap = await fetchWithCache<{ elements: unknown[] }>(
    "bootstrap",
    `${FPL_API_BASE}/bootstrap-static/`,
    CACHE_TTL
  );
  return corsJson(bootstrap.elements);
}

async function handleFixtures(): Promise<Response> {
  const data = await fetchWithCache<unknown>(
    "fixtures",
    `${FPL_API_BASE}/fixtures/`,
    CACHE_TTL
  );
  return corsJson(data);
}

async function handleGameweeks(): Promise<Response> {
  const bootstrap = await fetchWithCache<{ events: unknown[] }>(
    "bootstrap",
    `${FPL_API_BASE}/bootstrap-static/`,
    CACHE_TTL
  );
  return corsJson(bootstrap.events);
}

async function handlePriceChanges(): Promise<Response> {
  const current = await fetchWithCache<{ elements: unknown[] }>(
    "bootstrap",
    `${FPL_API_BASE}/bootstrap-static/`,
    CACHE_TTL
  );
  const currentElements: unknown[] = current.elements;

  const prevRaw = await getCached("price_snapshot");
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
              old_cost: prevEl.now_cost / 10,
              new_cost: el.now_cost / 10,
              change: (el.now_cost - prevEl.now_cost) / 10,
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
  }));
  await setCached("price_snapshot", JSON.stringify(snapshot), CACHE_TTL);

  return corsJson({ changes, count: changes.length });
}

async function handleXg(): Promise<Response> {
  const data = await fetchWithCache<unknown>(
    "understat",
    "https://understat.com/api/v1/players",
    CACHE_TTL * 24
  );
  return corsJson(data);
}

// ── Agent plan API ─────────────────────────────────────────────────────

async function handleGetPlan(): Promise<Response> {
  const raw = planStorage.get(DEFAULT_PLAN_KEY);
  if (!raw) {
    return corsJson({ error: "no plan published yet", plan: null }, 404);
  }
  return corsJson(raw);
}

async function handlePostPlan(request: Request): Promise<Response> {
  let body: unknown;
  try {
    body = await request.json();
  } catch {
    return corsJson({ error: "invalid JSON body" }, 400);
  }
  planStorage.set(DEFAULT_PLAN_KEY, body as PlanData);
  return corsJson({ ok: true, stored: true });
}

async function handlePostRun(request: Request): Promise<Response> {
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
  runStorage.set(runId, record);
  return corsJson({ ok: true, runId, status: "queued" }, 202);
}

async function handleGetRun(runId: string): Promise<Response> {
  const raw = runStorage.get(runId);
  if (!raw) {
    return corsJson({ error: "run not found" }, 404);
  }
  return corsJson(raw);
}

// ── Data refresh jobs ──────────────────────────────────────────────────

async function refreshFplData(): Promise<void> {
  console.log("[FPL] Refreshing bootstrap data...");
  await fetchWithCache<Record<string, unknown>>(
    "bootstrap",
    `${FPL_API_BASE}/bootstrap-static/`,
    CACHE_TTL
  );

  console.log("[FPL] Refreshing fixtures...");
  await fetchWithCache<unknown>(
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
      "Cache-Control": `public, max-age=${CACHE_TTL}`,
    },
  });
}
