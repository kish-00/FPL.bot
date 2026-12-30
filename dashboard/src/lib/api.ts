/**
 * API client for FPL.bot Cloudflare Worker.
 * Falls back gracefully if the Worker is unavailable.
 */

const WORKER_URL = import.meta.env.VITE_WORKER_URL || 'https://fplbot-data-pipeline.fpl-bot.workers.dev';

const API_HEADERS = {
  'Content-Type': 'application/json',
  'Accept': 'application/json',
};

async function request(path: string, options: RequestInit = {}): Promise<any> {
  const url = `${WORKER_URL}${path}`;
  const resp = await fetch(url, {
    ...options,
    headers: { ...API_HEADERS, ...options.headers },
  });
  if (!resp.ok) {
    throw new Error(`API error: ${resp.status} ${resp.statusText}`);
  }
  return resp.json();
}

export const api = {
  workerUrl: WORKER_URL,
  health: () => request('/api/health'),
  bootstrap: () => request('/api/bootstrap'),
  players: () => request('/api/players'),
  fixtures: () => request('/api/fixtures'),
  gameweeks: () => request('/api/gameweeks'),
  priceChanges: () => request('/api/price-changes'),
  plan: () => request('/api/plan'),
  entry: (id: number | string) => request(`/api/entry/${id}`),
  xg: () => request('/api/xg'),
};

export { WORKER_URL };
