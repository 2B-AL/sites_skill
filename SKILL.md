---
name: sites
description: Build, preview, and share a live web app (static site or React/Vite) on a hosted dev sandbox. Use when the user wants to create a website, prototype a web UI, get a shareable preview link, or publish an HTML/React demo to a URL. All actions go through scripts/sites.py against the Sites Skill Gateway.
---

# Sites Skill

Create a web app in a hosted dev sandbox, preview it at a URL, and share that URL.
You drive everything through one script. Do not call the gateway HTTP API directly,
do not ask the user for an API key, and never print tokens.

## The only command surface

```bash
python3 <skill_dir>/scripts/sites.py <command> [options]
```

Every call prints ONE JSON object. Parse it. On success `"ok": true`; on failure
`"ok": false` with `error.code` and often `error.retry_command`.

Zero-config: the gateway URL is baked into the skill (`config.json`), so there is
nothing to set up. The only one-time step is login, which the workflow triggers
for you. (Advanced override: `--api-base-url <url>` or `SITES_SKILL_API_BASE_URL`.)

## Fixed workflow — follow in order

1. **Check auth**: run `auth status`.
   - If it returns `AUTH_REQUIRED`, run the command in `error.retry_command`
     (this is `auth login`). Show the user the `login_url` it prints and wait for
     `status: "logged_in"`. Never ask the user for a token or API key.
2. **Create**: `create --name "<name>"` → note `site.site_id`.
3. **Write files**: `write-files --site-id <id> --from-dir <local_dir>`.
   Prefer `--from-dir`; build the site in a local folder first. Use the templates
   in `assets/templates/` as a starting point.
4. **Install/Start**: `start-dev --site-id <id> --command "<run cmd>" [--install-command "<install cmd>"]`.
   The result has `preview_url`.
5. **Inspect**: open/fetch `preview_url`. If changes are needed, go back to step 3.
6. **Share**: `share --site-id <id>` → return `share_url` to the user.

## Hard rules

- Always go through `scripts/sites.py`. Never hand-build HTTP requests.
- On `AUTH_REQUIRED`, `TOKEN_EXPIRED`, or `REFRESH_FAILED`: run `error.retry_command`,
  then retry the original command. Do not invent tokens.
- Prefer `write-files --from-dir <dir>` over many `--file` flags; never paste large
  file contents onto the command line.
- `delete` requires explicit confirmation: `delete --site-id <id> --confirm true`.
- Tokens, secrets, and sandbox access tokens never appear in output — do not try to
  print or log them.
- Only `preview_url` / `share_url` are user-facing links. Show those, not internals.

## Templates

- `assets/templates/static-html/` — a single static page. Start it with
  `start-dev --command "python3 -m http.server 3000"`.
- `assets/templates/react-vite/` — a React + Vite app on port 3000. Start it with
  `start-dev --install-command "npm install" --command "npm run dev"`.

## References (read when needed)

- `references/commands.md` — every command, its flags and example output.
- `references/auth.md` — login, token refresh, and auth error handling.
- `references/troubleshooting.md` — common Sites failures and fixes.
- `references/api-contract.md` — gateway response and error-code contract.
