import { bindings, defineConfig } from "cf/config";

/**
 * Secret-like files were detected but not read or migrated: .env.example. Only `secrets.required` entries are migrated.
 * @see https://developers.cloudflare.com/workers/configuration/secrets/
 */

export default defineConfig({
	worker: {
		name: "fplbot-data-pipeline",
		compatibilityDate: "2026-12-22",
		entrypoint: "src/index.ts",
		observability: {
			enabled: true,
		},
		env: {
			FPL_API_BASE_URL: bindings.text("https://fantasy.premierleague.com/api"),
			UNDERSTAT_BASE_URL: bindings.text("https://understat.com"),
			CACHE_TTL_SECONDS: bindings.text("3600"),
			FPL_KV: bindings.kv({
				id: "12da7de6a3c143159b4fb2b0486c21c1",
			}),
		},
	},
});
