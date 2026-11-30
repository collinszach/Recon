# Recon

Self-hosted job-application tracker + autonomous role scanner. Polls your target companies'
job boards daily, scores new roles against your profile with Claude, tracks every application,
and serves your career dashboard as the front page. Built for a Beelink NUC.

## Quickstart

```bash
cp .env.example .env
#   set ANTHROPIC_API_KEY
#   leave SCORING_MODE=stub to run free; switch to "live" for real Claude scoring
docker compose up --build
```

Then open **http://localhost:8000/** — the dashboard. The **● Recon Feed** tab goes live once
the API is up. Trigger the first scan from that tab's "Run scan now" button, or:

```bash
curl -X POST http://localhost:8000/api/scan/run
```

## What runs
- **db** — Postgres 16 + pgvector
- **redis** — queue/cache
- **api** — FastAPI: REST + serves the dashboard (`:8000`)
- **worker** — APScheduler, fires the daily scan at `SCAN_HOUR_LOCAL`

## Free dev mode
`SCORING_MODE=stub` runs the entire pipeline — fetch, reconcile, brief, pipeline — with a
heuristic scorer and **zero API spend**. Flip to `live` when you want real fit scoring.

## Daily flow
1. Worker wakes at 06:00 local.
2. Each non-snoozed company's ATS JSON endpoint is fetched (polite delays, descriptive UA).
3. Roles are reconciled: new / changed / closed.
4. New + changed roles are scored against your profile.
5. A single Markdown brief is written and shown on the Recon Feed tab.

## MCP
Recon's tools are exposed over MCP two ways (both read the same DB as the API):

- **Remote (claude.ai connector, scheduled tasks):** the `mcp` compose service serves
  streamable HTTP on `127.0.0.1:8011`, routed by cloudflared to `recon-mcp.zacharyjcollins.com`.
  Set `RECON_MCP_TOKEN` (32+ chars) in `.env`, then add a custom connector in claude.ai with
  URL `https://recon-mcp.zacharyjcollins.com/mcp/<RECON_MCP_TOKEN>`. Claude Code can use
  `https://recon-mcp.zacharyjcollins.com/mcp` with `Authorization: Bearer <token>` instead.
- **Local (stdio):** `docker compose exec api python -m recon_mcp`.

Read tools are always on; `RECON_MCP_WRITE=true` adds pipeline/company/startup writes and
`RECON_MCP_ALLOW_SCAN=true` adds `run_scan`. See `api/recon_mcp/` and `CLAUDE.md`.

## First-run checklist
- [ ] Set `ANTHROPIC_API_KEY` in `.env`
- [ ] Verify ATS slugs in `api/seed/companies.py` (some are best-effort guesses)
- [ ] Put Cloudflare Access in front of the tunnel before exposing publicly
- [ ] Keep `SCORING_MODE=stub` until you've confirmed scans look right, then go `live`

See `SPEC.md` for the full design and `CLAUDE.md` for the operating manual.
