import { bootstrapStaticSchema } from "./schema";
import { fetchWithCache, getCached, setCached } from "./kv";
import { fetchUnderstatPlayers } from "./understat";

export interface Env {
  FPL_KV: KVNamespace;
}

const FPL_API_BASE = "https://fantasy.premierleague.com/api";
const CACHE_TTL = 3600; // 1 hour

interface FPLPlayer {
  id: number;
  web_name: string;
  now_cost: number;
  element_type: number;
  team: number;
}

interface FBootstrapStatic {
  elements: FPLPlayer[];
  teams: Array<{ id: number; name: string }>;
  element_types: Array<{ id: number; singular_name_short: string }>;
  events: Array<{ id: number; name: string; is_next: boolean; is_current: boolean }>;
}

// ── Cron trigger: scheduled data refresh ───────────────────────────────────

export default {
  async scheduled(controller: ScheduledController, env: Env, ctx: ExecutionContext): Promise<void> {
    const cron = controller.cron;

    if (cron.includes("*/6")) {
      ctx.waitUntil(refreshFplData(env));
    } else if (cron.includes("18 * * 4")) {
      ctx.waitUntil(refreshFplData(env));
      ctx.waitUntil(fetchUnderstatData(env));
    } else if (cron.includes("10 * * 6")) {
      ctx.waitUntil(fetchUnderstatData(env));
    }
  },

  // ── HTTP handlers ────────────────────────────────────────────────────────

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
      return new Response(JSON.stringify({ status: "ok", ts: Date.now() }), {
        headers: { "Content-Type": "application/json" },
      });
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
      return handleGetRun(env, runMatch[1]);
    }
    if (path === "/api/run" && request.method === "POST") {
      return handlePostRun(request, env);
    }

    return new Response(JSON.stringify({ error: "not found" }), {
      status: 404,
      headers: { "Content-Type": "application/json" },
    });
  },
};

// ── Route handlers ─────────────────────────────────────────────────────────

async function handleBootstrap(env: Env): Promise<Response> {
  const data = await fetchWithCache<FBootstrapStatic>(
    env.FPL_KV,
    "bootstrap",
    `${FPL_API_BASE}/bootstrap-static/`,
    CACHE_TTL
  );
  return corsJson(data);
}

async function handlePlayers(env: Env): Promise<Response> {
  const bootstrap = await fetchWithCache<FBootstrapStatic>(
    env.FPL_KV,
    "bootstrap",
    `${FPL_API_BASE}/bootstrap-static/`,
    CACHE_TTL
  );
  return corsJson(bootstrap.elements);
}

async function handleFixtures(env: Env): Promise<Response> {
  const data = await fetchWithCache<unknown>(
    env.FPL_KV,
    "fixtures",
    `${FPL_API_BASE}/fixtures/`,
    CACHE_TTL
  );
  return corsJson(data);
}

async function handleGameweeks(env: Env): Promise<Response> {
  const bootstrap = await fetchWithCache<FBootstrapStatic>(
    env.FPL_KV,
    "bootstrap",
    `${FPL_API_BASE}/bootstrap-static/`,
    CACHE_TTL
  );
  return corsJson(bootstrap.events);
}

async function handlePriceChanges(env: Env): Promise<Response> {
  const current = await fetchWithCache<FBootstrapStatic>(
    env.FPL_KV,
    "bootstrap",
    `${FPL_API_BASE}/bootstrap-static/`,
    CACHE_TTL
  );
  const currentElements = current.elements;

  // Compare with previously cached prices
  const prevRaw = await env.FPL_KV.get("price_snapshot");
  const changes: Array<{
    id: number;
    web_name: string;
    old_cost: number;
    new_cost: number;
    change: number;
  }> = [];

  if (prevRaw) {
    const prev = JSON.parse(prevRaw) as Array<{
      id: number;
      now_cost: number;
      web_name: string;
    }>;
    const prevMap = new Map(prev.map((p) => [p.id, p]));

    for (const el of currentElements) {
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

  // Save current snapshot
  const snapshot = currentElements.map((e) => ({
    id: e.id,
    now_cost: e.now_cost,
    web_name: e.web_name,
  }));
  await env.FPL_KV.put("price_snapshot", JSON.stringify(snapshot));

  return corsJson({ changes, count: changes.length });
}

async function handleXg(env: Env): Promise<Response> {
  const data = await fetchWithCache<unknown>(
    env.FPL_KV,
    "understat",
    "https://understat.com/api/v1/players",
    CACHE_TTL * 24
  );
  return corsJson(data);
}

// ── Agent plan API ─────────────────────────────────────────────────────────

async function handleGetPlan(env: Env): Promise<Response> {
  const raw = await env.FPL_KV.get("agent_plan");
  if (!raw) {
    return corsJson({ error: "no plan published yet", plan: null }, 404);
  }
  try {
    return corsJson(JSON.parse(raw));
  } catch {
    return corsJson({ error: "corrupt plan cache", plan: null }, 500);
  }
}

async function handlePostPlan(request: Request, env: Env): Promise<Response> {
  let body: unknown;
  try {
    body = await request.json();
  } catch {
    return corsJson({ error: "invalid JSON body" }, 400);
  }
  await env.FPL_KV.put("agent_plan", JSON.stringify(body));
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
  const record = {
    id: runId,
    status: "queued",
    createdAt: Date.now(),
    request: body,
  };
  await env.FPL_KV.put(`run:${runId}`, JSON.stringify(record));
  return corsJson({ ok: true, runId, status: "queued" }, 202);
}

async function handleGetRun(env: Env, runId: string): Promise<Response> {
  const raw = await env.FPL_KV.get(`run:${runId}`);
  if (!raw) {
    return corsJson({ error: "run not found" }, 404);
  }
  try {
    return corsJson(JSON.parse(raw));
  } catch {
    return corsJson({ error: "corrupt run record" }, 500);
  }
}

// ── Data refresh jobs ──────────────────────────────────────────────────────

async function refreshFplData(env: Env): Promise<void> {
  console.log("[FPL] Refreshing bootstrap data...");
  await fetchWithCache<FBootstrapStatic>(
    env.FPL_KV,
    "bootstrap",
    `${FPL_API_BASE}/bootstrap-static/`,
    CACHE_TTL,
    { force: true }
  );

  console.log("[FPL] Refreshing fixtures...");
  await fetchWithCache<unknown>(
    env.FPL_KV,
    "fixtures",
    `${FPL_API_BASE}/fixtures/`,
    CACHE_TTL,
    { force: true }
  );

  console.log("[FPL] Data refresh complete");
}

async function fetchUnderstatData(env: Env): Promise<void> {
  console.log("[Understat] Fetching xG/xA data...");
  try {
    await fetchUnderstatPlayers(env.FPL_KV);
    console.log("[Understat] Data stored");
  } catch (err) {
    console.error("[Understat] Failed:", err);
  }
}

// ── Helpers ────────────────────────────────────────────────────────────────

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
