# Troubleshooting

All failures are JSON: `{"ok": false, "action": "...", "error": {"code": "...", "message": "..."}}`.
Match on `error.code` first.

## Login / tokens

- `AUTH_REQUIRED` / `TOKEN_EXPIRED` / `REFRESH_FAILED` → run `error.retry_command`
  (an `auth login`) and retry the original command. See `auth.md`.
- `NETWORK` ("Cannot reach Sites gateway") → the gateway URL is wrong or the
  service is down. Confirm `--api-base-url` / `SITES_SKILL_API_BASE_URL`.
- "Auth file has unsafe permissions and could not be repaired" → fix the file
  system permissions on `~/.openclaw/sites-skill/` and retry.

## Creating and editing

- `VALIDATION_ERROR` → a flag is missing or malformed (e.g. `create` needs
  `--name`; `delete` needs `--confirm true`; `write-files` needs `--from-dir` or
  `--file`). Read the message and fix the arguments.
- `SITE_NOT_FOUND` → the `site_id` is wrong or not owned by you. Run `list` to find
  the correct `site_id`.
- `FORBIDDEN` → your login lacks the required scope, or you do not own the site.
  Stop and report to the user; do not retry blindly.

## Running commands and dev servers

- `COMMAND_FAILED` → the command exited non-zero. Inspect `stdout`/`stderr` in the
  response, fix the project files with `write-files`, and retry.
- `start-dev` returns but `preview_url` shows nothing → the server may bind to the
  wrong port. Ensure it listens on `0.0.0.0` and the port you passed (default 3000).
  For Vite, the template already sets `host` and `port: 3000`.
- `SANDBOX_TIMEOUT` → a sandbox operation timed out. Retry once, or run
  `refresh --site-id <id>` to extend the sandbox TTL, then retry.

## Rate limiting

- `RATE_LIMITED` → wait for `error.retry_after_sec` seconds (if present) and retry.

## Sandbox expired

- If a previously working site stops responding, run `refresh --site-id <id>` to
  extend the TTL. If the sandbox is already gone, `create` a new site and
  `write-files` again.
