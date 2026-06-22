# Sites Skill

A portable Skill that lets any Skill-capable agent build, preview, and share a web
app on a hosted dev sandbox. It depends only on Python 3 (standard library) and the
scripts shipped here — no MCP runtime, npm, pnpm, or curl required.

The agent-facing contract lives in [`SKILL.md`](SKILL.md). Everything is driven
through a single CLI:

```bash
python3 scripts/sites.py <command> [options]
```

## Layout

```
SKILL.md                     Agent instructions and fixed workflow
scripts/
  sites.py                   CLI entrypoint (all commands)
  sites_auth.py              Device login + automatic token refresh
  sites_http.py              Minimal HTTPS client + gateway envelope parsing
  sites_state.py             0600 token cache
  sites_util.py              JSON output contract + helpers
references/                  Detailed command, auth, troubleshooting, API docs
assets/templates/            static-html and react-vite starters
```

## Configuration

The skill is zero-config for end users: the gateway URL is baked into
[`config.json`](config.json) at publish time, so after install they only need to
log in once (the workflow triggers it).

**Publisher step (once):** set the deployed gateway URL in `config.json`:

```json
{ "api_base_url": "https://<faas-public-domain>" }
```

Resolution order (highest first): `--api-base-url` flag → `SITES_SKILL_API_BASE_URL`
env → cached value (from a previous login) → bundled `config.json`. The flag/env
are only needed for local dev or to override the bundled default. While
`config.json` still holds the `REPLACE_…` placeholder, the bundled default is
ignored (behaviour unchanged) so you can publish it filled-in later.

Token cache: `~/.openclaw/sites-skill/auth.json` (override with
`SITES_SKILL_AUTH_FILE`), stored with `0600` permissions. The CLI never prints
tokens or platform secrets.

The gateway itself (the server that holds the platform key and talks to the
k8s-e2b control plane) lives in `k8s-e2b-sandbox/sites-mcp/`.
