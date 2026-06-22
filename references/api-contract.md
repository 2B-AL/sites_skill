# Gateway API contract

The Skill CLI talks to the Sites Skill Gateway over HTTPS. Agents do not call this
directly — it is documented here so the CLI output is understandable.

## Response envelope

The gateway returns `{ "ok": true, "request_id": "...", "action": "...", "data": {...} }`
on success and `{ "ok": false, "request_id": "...", "action": "...", "error": {...} }`
on failure. The CLI re-emits this as a flattened single JSON line: the gateway's
`data` fields are merged next to `ok`/`action`, and `error` is passed through.

## Endpoints (CLI → gateway)

| CLI command | Method | Path |
| --- | --- | --- |
| `auth status` | GET | `/v1/auth/me` |
| `auth login` | POST | `/v1/auth/device/start`, then `POST /v1/auth/device/poll` |
| (auto refresh) | POST | `/v1/auth/refresh` |
| `auth logout` | POST | `/v1/auth/logout` |
| `create` | POST | `/v1/sites` |
| `list` | GET | `/v1/sites` |
| `get` | GET | `/v1/sites/{site_id}` |
| `write-files` | POST | `/v1/sites/{site_id}/files` |
| `run` | POST | `/v1/sites/{site_id}/commands` |
| `start-dev` | POST | `/v1/sites/{site_id}/dev` |
| `preview` | GET | `/v1/sites/{site_id}/preview` |
| `share` | GET | `/v1/sites/{site_id}/share` |
| `refresh` | POST | `/v1/sites/{site_id}/refresh` |
| `delete` | DELETE | `/v1/sites/{site_id}?confirm=true` |

## Authorization

All `/v1/sites/**` and `/v1/auth/me` requests carry `Authorization: Bearer <access_token>`.
The access token is short-lived (~15 min) and scope-bound. Owner isolation is
enforced server-side from the token's subject; the client never sends an owner key.

Scopes: `sites:read` (list/get/preview/share), `sites:write`
(create/write-files/run/start-dev/refresh), `sites:delete` (delete).

## Error codes

| code | HTTP | meaning |
| --- | --- | --- |
| `AUTH_REQUIRED` | 401 | not authenticated |
| `TOKEN_EXPIRED` | 401 | access token expired (auto-refreshed by the CLI) |
| `REFRESH_FAILED` | 401 | refresh token invalid/expired/revoked |
| `FORBIDDEN` | 403 | missing scope or not the owner |
| `SITE_NOT_FOUND` | 404 | unknown or unauthorized site_id |
| `VALIDATION_ERROR` | 400 | bad arguments |
| `COMMAND_FAILED` | 422 | a sandbox command exited non-zero |
| `SANDBOX_TIMEOUT` | 503/504 | a sandbox operation timed out |
| `RATE_LIMITED` | 429 | too many requests |
| `NETWORK` | — | the CLI could not reach the gateway |
| `INTERNAL` | 500 | unexpected server error (report `request_id`) |
