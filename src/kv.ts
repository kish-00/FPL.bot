/**
 * KV storage helpers with TTL support.
 *
 * Cloudflare KV doesn't have built-in per-key TTL for `put()` with
 * `expirationTtl` in seconds. We store data with an explicit expiry
 * timestamp and check it on read.
 */

export interface CachedData<T> {
  value: T;
  expiry: number; // Unix timestamp in seconds
}

const DEFAULT_TTL_SECONDS = 3600;

/**
 * Fetch data from a URL, using KV cache if available and not expired.
 * If force is true, bypass cache and refetch.
 */
export async function fetchWithCache<T>(
  kv: KVNamespace,
  key: string,
  url: string,
  ttlSeconds: number,
  opts?: { force?: boolean }
): Promise<T> {
  const force = opts?.force ?? false;

  if (!force) {
    const cached = await getCached<T>(kv, key);
    if (cached !== null) {
      return cached;
    }
  }

  const response = await fetch(url, {
    headers: { "User-Agent": "fplbot-data-pipeline/0.1.0" },
  });
  if (!response.ok) {
    throw new Error(`HTTP ${response.status} fetching ${url}`);
  }
  const data = (await response.json()) as T;

  await setCached(kv, key, data, ttlSeconds);
  return data;
}

/**
 * Get cached data from KV, checking expiry.
 */
export async function getCached<T>(kv: KVNamespace, key: string): Promise<T | null> {
  const raw = await kv.get(key);
  if (!raw) return null;

  try {
    const parsed = JSON.parse(raw) as CachedData<T>;
    if (Date.now() / 1000 > parsed.expiry) {
      // Expired
      await kv.delete(key);
      return null;
    }
    return parsed.value;
  } catch {
    // Not in our wrapper format (legacy), treat as cache miss
    return null;
  }
}

/**
 * Set data in KV with an expiry timestamp.
 */
export async function setCached<T>(
  kv: KVNamespace,
  key: string,
  value: T,
  ttlSeconds: number
): Promise<void> {
  const payload: CachedData<T> = {
    value,
    expiry: Date.now() / 1000 + ttlSeconds,
  };
  await kv.put(key, JSON.stringify(payload));
}
