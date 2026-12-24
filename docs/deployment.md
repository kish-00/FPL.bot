# Deployment

FPL.bot is designed to run on Cloudflare's free tier:

| Component | Platform | Free-tier allowance |
|---|---|---|
| Data API & cron refreshes | Cloudflare Workers | 100,000 requests/day |
| Cache | Workers KV | 1 GB storage |
| Dashboard | Cloudflare Pages | 500 builds/month |
| ML inference | Local Python (scikit-learn / ONNX) | No API cost |

You can use the Python CLI without deploying anything. Deployment is only needed if you want your own hosted data API and dashboard.

## 1. Prerequisites

- Node.js 20+ and npm
- A Cloudflare account
- Authenticate Wrangler: `npx wrangler login`

## 2. Create your own KV namespace

`wrangler.jsonc` binds `FPL_KV` to a namespace ID from the project's Cloudflare account. If you deploy to **your own** account, create a namespace and update the `id` (and `preview_id`) in `wrangler.jsonc`:

```bash
npx wrangler kv namespace create FPL_KV
npx wrangler kv namespace create FPL_KV --preview
```

Copy the returned IDs into `wrangler.jsonc` under `kv_namespaces`.

Cron triggers are already defined in `wrangler.jsonc`:

| Cron | Job |
|---|---|
| `0 */6 * * *` | Refresh FPL bootstrap & fixtures |
| `0 18 * * 4` | Refresh FPL data + Understat xG/xA |
| `0 10 * * 6` | Refresh Understat xG/xA |

## 3. Deploy the Worker

```bash
npm install
npx wrangler dev          # local preview at http://127.0.0.1:8787
npx wrangler deploy       # uses wrangler.jsonc
```

Verify: `curl https://<your-worker>.<your-subdomain>.workers.dev/api/health`.

Available routes are listed in [Architecture](architecture.md#cloudflare-worker-src).

## 4. Deploy the dashboard

```bash
cd dashboard
npm install
VITE_WORKER_URL=https://<your-worker>.<your-subdomain>.workers.dev npm run build
npx wrangler pages deploy dist --project-name fplbot-dashboard
```

If `VITE_WORKER_URL` is omitted, `dashboard/src/lib/api.ts` defaults to the project's deployed Worker. For local development against your local Worker:

```bash
cd dashboard
VITE_WORKER_URL=http://127.0.0.1:8787 npm run dev
```

## 5. Optional: point the Python client at your Worker

```bash
export FPLBOT_WORKER_URL="https://<your-worker>.<your-subdomain>.workers.dev"
fplbot players --limit 5
```

If the Worker is unreachable, `CloudflareClient` falls back automatically to the direct FPL API. See [Configuration](configuration.md).

## 6. CI/CD (GitHub Actions)

`.github/workflows/ci.yml` runs on pushes and PRs to `main`:

- `lint-and-test`: `ruff`, `black --check`, `mypy`, `pytest` with coverage
- `worker`: `npm install`, `npx tsc --noEmit`
- `dashboard`: `npm install`, `npm run build`, plus a Pages preview deploy on PRs when a token is configured
- `deploy-worker`: on pushes to `main` when `CLOUDFLARE_API_TOKEN` is set

To enable automatic deploys in your fork, add repository secrets `CLOUDFLARE_API_TOKEN` and `CLOUDFLARE_ACCOUNT_ID` (and update `wrangler.jsonc` with your KV namespace ID). Without them, CI still runs all checks and skips deployment.

## Troubleshooting

- **KV binding errors on deploy:** create your own `FPL_KV` namespace and update `wrangler.jsonc`.
- **Dashboard health check fails:** verify `VITE_WORKER_URL`, confirm `/api/health` responds, and check CORS (handled in `src/index.ts`).
- **Stale data:** cron refreshes run every 6 hours; the Worker cache TTL is 3600s. Force a refresh by calling the cron handler locally or redeploying.
