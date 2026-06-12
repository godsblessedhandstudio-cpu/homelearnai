# Mobile ↔ Desktop CLI Sync Bridge

This app exposes a small, token-authenticated **sync bridge** so a mobile app
and a desktop CLI can manage the same homeschool data and stay in **real-time
sync**. Both clients talk to the same surface in this Laravel backend:

- **Mobile app** → REST + SSE over HTTP (`/api/sync/*`)
- **Desktop CLI** → the same REST/SSE, or the local Artisan commands
  (`php artisan sync:*`) when it runs on the same machine as the backend.

Everything flows through one service (`App\Services\SyncService`) and one
append-only change log (`sync_events`), so the two clients never diverge.

```
        ┌────────────┐   push/pull/stream   ┌───────────────────┐
        │ Mobile app │ ───────────────────► │  Laravel backend  │
        └────────────┘  ◄─── real-time SSE  │  /api/sync/*      │
                                            │  SyncService      │
        ┌────────────┐   sync:listen / push │  sync_events log  │
        │ Desktop CLI│ ◄──────────────────► │                   │
        └────────────┘                      └───────────────────┘
```

## Concepts

- **Device** — a paired client (`mobile`, `desktop_cli`, or `web`). Each holds a
  bearer **token**. See the `sync_devices` table / `SyncDevice` model.
- **Cursor** — the auto-incrementing `sync_events.id`. Clients remember the last
  cursor they saw and pull/stream "everything after" it. This is what makes sync
  resumable and gap-free.
- **Change envelope** — one logged change:

  ```json
  {
    "cursor": 42,
    "entity": "subject",
    "id": "7",
    "action": "create",            // create | update | delete
    "origin_device_id": 3,         // null = made via the web UI/server
    "payload": { "...": "..." },   // full row attributes (null for deletes)
    "at": "2026-06-12T10:00:00+00:00"
  }
  ```

- **Synced entities** (configurable in `config/sync.php`):
  `child`, `subject`, `unit`, `topic`, `session`, `flashcard`, `review`.

## 1. Pairing

### Option A — local provisioning (desktop CLI on the backend host)

```bash
php artisan sync:pair you@example.com --type=desktop_cli --name="Studio Mac"
# → prints a bearer token (shown once)

# JSON for scripting:
php artisan sync:pair you@example.com --type=desktop_cli --json
# {"device_id":3,"name":"Studio Mac","type":"desktop_cli","token":"...","cursor":0}
```

### Option B — pairing code (remote mobile app)

```bash
php artisan sync:pair you@example.com --type=mobile --name="iPhone" --code-only
# → "Pairing code for iPhone: ABCD-2345"   (valid for SYNC_PAIRING_TTL seconds)
```

The mobile app redeems the code for a token:

```http
POST /api/sync/pair
Content-Type: application/json

{ "code": "ABCD-2345", "name": "iPhone 15", "type": "mobile" }
```

```json
{ "token": "…", "device": { "id": 4, "name": "iPhone 15", "type": "mobile" }, "cursor": 0 }
```

All authenticated calls then send: `Authorization: Bearer <token>`.

Manage devices:

```bash
php artisan sync:devices                 # list all
php artisan sync:devices you@example.com # list for one user
php artisan sync:devices --revoke=4      # revoke a device
```

## 2. Initial state — snapshot

```http
GET /api/sync/snapshot
Authorization: Bearer <token>
```

Returns the full current state plus the cursor to resume from:

```json
{
  "cursor": 128,
  "generated_at": "2026-06-12T10:00:00+00:00",
  "data": {
    "child": [ … ], "subject": [ … ], "unit": [ … ],
    "topic": [ … ], "session": [ … ], "flashcard": [ … ], "review": [ … ]
  }
}
```

## 3. Incremental pull

```http
GET /api/sync/pull?since=128
Authorization: Bearer <token>
```

```json
{ "events": [ {envelope}, … ], "cursor": 131, "head": 131 }
```

Poll with the returned `cursor`, or use the real-time stream below.

## 4. Real-time updates (SSE)

```http
GET /api/sync/stream?since=131
Authorization: Bearer <token>
Accept: text/event-stream
```

The connection stays open and emits each new change as it lands:

```
event: ready
data: {"cursor":131}

data: {"cursor":132,"entity":"session","id":"55","action":"update", … }

: keep-alive
```

Reconnect with the last seen cursor after an `event: timeout` (connection
lifetime is `SYNC_STREAM_TIMEOUT` seconds) or any network drop — no events are
lost because the cursor is durable.

> The desktop CLI can consume the same feed locally without HTTP:
> ```bash
> php artisan sync:listen you@example.com --json | my-desktop-cli ingest
> ```

## 5. Writing changes (full management)

Create / update / delete any synced entity. Send a batch:

```http
POST /api/sync/push
Authorization: Bearer <token>
Content-Type: application/json

{
  "changes": [
    { "entity": "subject", "action": "create",
      "payload": { "name": "Mathematics", "color": "#FF6B6B", "child_id": 1 } },
    { "entity": "unit", "action": "update", "id": 9,
      "payload": { "name": "Fractions" } },
    { "entity": "session", "action": "delete", "id": 55 }
  ]
}
```

```json
{
  "results": [
    { "ok": true, "entity": "subject", "action": "create", "id": "7", "cursor": 132 },
    { "ok": true, "entity": "unit", "action": "update", "id": "9", "cursor": 133 },
    { "ok": true, "entity": "session", "action": "delete", "id": "55", "cursor": 134 }
  ],
  "cursor": 134
}
```

The desktop CLI can do the same locally:

```bash
echo '{"entity":"subject","action":"create","payload":{"name":"Art","child_id":1}}' \
  | php artisan sync:push --device=3
```

### Field reference

`payload` accepts the model's fillable fields:

| entity     | key fields |
|------------|-----------|
| `child`    | `name`, `grade`, `independence_level` (owner forced to your user) |
| `subject`  | `name`, `color`, `child_id` (owner forced to your user) |
| `unit`     | `subject_id`, `name`, `description`, `target_completion_date` |
| `topic`    | `unit_id`, `title`, `description`, `learning_content`, `estimated_minutes`, `required` |
| `session`  | `topic_id`, `child_id`, `status`, `commitment_type`, `scheduled_*`, `notes` |
| `flashcard`| `topic_id`/`unit_id`, `card_type`, `question`, `answer`, `hint`, … |
| `review`   | `session_id`/`flashcard_id`, `child_id`, `topic_id`, `interval_days`, `ease_factor`, `status`, `due_date` |

## Security model

- Tokens are random 48-char strings stored only as SHA-256 hashes.
- Every write is scoped to the device's owning user. A device **cannot** read or
  modify another user's data, and the server refuses any change whose parent FK
  (`subject_id`, `unit_id`, …) points into another user's tree.
- Pairing codes are single-use and expire (`SYNC_PAIRING_TTL`, default 600s).

## Configuration (`config/sync.php`)

| env | default | meaning |
|-----|---------|---------|
| `SYNC_ENABLED` | `true` | master switch (also gates web-UI change tracking) |
| `SYNC_PAIRING_TTL` | `600` | pairing-code lifetime (seconds) |
| `SYNC_POLL_INTERVAL` | `1` | SSE / `sync:listen` poll interval (seconds) |
| `SYNC_STREAM_TIMEOUT` | `300` | max SSE connection lifetime (0 = unlimited) |

## How real-time works without extra infrastructure

The bridge records every create/update/delete (from the API **and** the web UI,
via `App\Observers\SyncObserver`) into the `sync_events` log. The SSE endpoint
and `sync:listen` tail that log and push new rows to clients. This needs no
WebSocket server — only the existing database. If you later run Supabase
Realtime or Laravel Reverb, you can broadcast the same envelopes over a socket;
the cursor contract stays identical.
