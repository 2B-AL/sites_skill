# Sites Skill commands

All commands are subcommands of `scripts/sites.py` and print a single JSON object.

Global option:

- `--api-base-url <url>` — Sites gateway base URL. Normally unnecessary: the URL is
  baked into the skill's `config.json`. Resolution order (highest first):
  `--api-base-url` → `SITES_SKILL_API_BASE_URL` env → cached value → bundled
  `config.json`. On `auth login` the resolved value is persisted to the token cache.

## auth status

Check the current login state (verified server-side via `/v1/auth/me`).

```bash
python3 scripts/sites.py auth status
```

```json
{"ok": true, "action": "auth status", "status": "logged_in",
 "user": {"subject": "...", "email": "you@bytedance.com", "name": "You"},
 "scopes": ["sites:read", "sites:write", "sites:delete"],
 "access_token_expires_at": "2026-06-22T12:15:00+00:00"}
```

If not logged in, returns `error.code = AUTH_REQUIRED` with a `retry_command`.

## auth login

Start the Bytedance SSO device login. Prints a `login_url` for the user, opens a
browser when possible, then polls until login completes and caches the tokens.

```bash
python3 scripts/sites.py auth login
python3 scripts/sites.py auth login --no-browser          # headless: just print login_url
python3 scripts/sites.py auth login --timeout 600         # wait up to 10 minutes
python3 scripts/sites.py auth login --session-id <id>     # resume polling a started session
```

## auth logout

Revoke the refresh token on the server and clear the local cache.

```bash
python3 scripts/sites.py auth logout
```

## create

```bash
python3 scripts/sites.py create --name "My Site" \
  [--template-id node] [--workspace-root /workspace] [--app-port 3000] \
  [--ttl-sec 3600] [--public-preview | --private-preview]
```

Preview is public (browser-friendly) by default. Returns `data.site` with `site_id`.

## list / get

```bash
python3 scripts/sites.py list
python3 scripts/sites.py get --site-id <id>
```

## write-files

Upload files into the dev workspace. Prefer `--from-dir`.

```bash
python3 scripts/sites.py write-files --site-id <id> --from-dir ./my-app
python3 scripts/sites.py write-files --site-id <id> --from-dir ./my-app --remote-prefix app
python3 scripts/sites.py write-files --site-id <id> --file index.html=./local/index.html --file style.css=./local/style.css
```

- `--from-dir <dir>` uploads every file under `<dir>` recursively; remote paths are
  relative to `<dir>` (optionally prefixed by `--remote-prefix`).
- `--file <remote>=<local>` uploads one file; repeatable.
- Text files are sent as UTF-8; binary files are base64-encoded automatically.
- Per-file limit is 5 MiB.

## run

Run a non-interactive command in the dev sandbox workspace.

```bash
python3 scripts/sites.py run --site-id <id> --command "npm install" [--cwd app] [--timeout-ms 600000]
```

Returns `exit_code`, `stdout`, `stderr`, `truncated`.

## start-dev

Start a long-running dev server and return a preview URL.

```bash
python3 scripts/sites.py start-dev --site-id <id> --command "npm run dev" \
  [--install-command "npm install"] [--port 3000] [--cwd app] [--timeout-ms 600000]
```

Returns `preview_url` and `preview_headers` (non-empty only for private previews).

## preview / share

```bash
python3 scripts/sites.py preview --site-id <id>
python3 scripts/sites.py share --site-id <id>
```

`share_url` and `preview_url` both point at the current dev sandbox route.

## refresh

```bash
python3 scripts/sites.py refresh --site-id <id> [--role dev|all] [--ttl-sec 3600]
```

## delete

Requires explicit confirmation.

```bash
python3 scripts/sites.py delete --site-id <id> --confirm true
```
