# Authentication

The Sites Skill never uses a platform API key. It authenticates the current user
with short-lived tokens issued by the Sites Skill Gateway, and refreshes them
automatically. As an agent you only ever run `scripts/sites.py`; you never handle
raw tokens.

## How login works (device flow)

1. `auth login` calls `POST /v1/auth/device/start`. The gateway returns a
   `login_url` and a one-time `session_id` (valid ~5 minutes).
2. The script tries to open `login_url` in a browser. In a headless environment,
   show the `login_url` to the user and ask them to open it.
3. The user completes Bytedance SSO in the browser.
4. The script polls `POST /v1/auth/device/poll` until it returns the tokens, then
   stores them in the local cache and prints `status: "logged_in"`.

If login does not finish before the timeout, you get `AUTH_REQUIRED` with a
`session_id` and a `retry_command` like `... auth login --session-id <id>` so you
can resume polling the same session.

## Token cache

- Location: `~/.openclaw/sites-skill/auth.json` (override with `SITES_SKILL_AUTH_FILE`).
- Permissions are forced to `0600`; if they are too open the script repairs them,
  and refuses to run if repair fails.
- Contents: gateway URL, user email/subject, access token (short TTL, ~15 min),
  and refresh token (longer TTL, ~7 days). The script reads these; you should not.

## Automatic refresh

Before every Sites call the script checks the access token. If it is expired it
silently calls `POST /v1/auth/refresh` using the refresh token (which is rotated
each time). You usually never see this.

## Handling auth errors

| code | meaning | what to do |
| --- | --- | --- |
| `AUTH_REQUIRED` | not logged in | run `error.retry_command` (an `auth login`), then retry |
| `TOKEN_EXPIRED` | access token expired | retried automatically; if it still fails, run `auth login` |
| `REFRESH_FAILED` | refresh token invalid/expired/revoked | run `auth login` again |
| `FORBIDDEN` | logged in but missing scope, or not the owner | stop and tell the user |

Never ask the user for an API key or a token. Never write a token into a file,
command, or chat message.
