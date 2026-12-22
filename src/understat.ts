/**
 * Understat xG/xA client.
 *
 * Understat doesn't have a public JSON API, so we scrape the embedded
 * JSON from their HTML pages. This is cached for 48 hours to minimize
 * load on their servers.
 */

export async function fetchUnderstatPlayers(env: KVNamespace): Promise<unknown> {
  const cached = await env.get("understat_players");
  if (cached) {
    try {
      return JSON.parse(cached);
    } catch {
      // fall through to refetch
    }
  }

  const res = await fetch("https://understat.com/league/EPL", {
    headers: { "User-Agent": "Mozilla/5.0 (FPL.bot data pipeline)" },
  });
  if (!res.ok) {
    throw new Error(`Understat HTTP ${res.status}`);
  }
  const html = await res.text();

  const match = html.match(/var teamsData\s*=\s*JSON\.parse\('(.+?)'\)/);
  if (!match) {
    throw new Error("Could not find teamsData in Understat HTML");
  }

  const raw = match[1].replace(/\\'/g, "'").replace(/\\\\/g, "\\");
  const teamsData = JSON.parse(raw);

  await env.put("understat_players", JSON.stringify(teamsData), {
    expirationTtl: 86400 * 2, // 2 days
  });

  return teamsData;
}

export async function fetchUnderstatFixtures(env: KVNamespace): Promise<unknown> {
  const cached = await env.get("understat_fixtures");
  if (cached) {
    try {
      return JSON.parse(cached);
    } catch {
      // fall through
    }
  }

  const res = await fetch("https://understat.com/league/EPL/fixtures", {
    headers: { "User-Agent": "Mozilla/5.0 (FPL.bot data pipeline)" },
  });
  if (!res.ok) {
    throw new Error(`Understat fixtures HTTP ${res.status}`);
  }
  const html = await res.text();

  const match = html.match(/var fixturesData\s*=\s*JSON\.parse\('(.+?)'\)/);
  if (!match) {
    throw new Error("Could not find fixturesData in Understat HTML");
  }

  const raw = match[1].replace(/\\'/g, "'").replace(/\\\\/g, "\\");
  const fixturesData = JSON.parse(raw);

  await env.put("understat_fixtures", JSON.stringify(fixturesData), {
    expirationTtl: 86400, // 1 day
  });

  return fixturesData;
}
