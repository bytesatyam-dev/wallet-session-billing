# Wallet-based per-minute session billing

Django + Django REST Framework backend for paid 1:1 consultations: prepaid wallet, mock recharge,
session state machine, per-minute billing, automatic end when balance runs out.

## Setup

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python manage.py migrate        # SQLite by default
python manage.py runserver
```

PostgreSQL (recommended; needed for real row-lock behaviour):

```bash
docker compose up -d db
export POSTGRES_DB=wallet POSTGRES_USER=postgres POSTGRES_PASSWORD=postgres POSTGRES_HOST=localhost
python manage.py migrate
```

## Run tests

```bash
pytest
```

23 tests (21 run on SQLite, 2 skipped): the 6 required scenarios in `tests/test_required_scenarios.py`, edge cases in
`tests/test_extra.py`, `talk_seconds` in `tests/test_talk_seconds.py`, and real concurrent-request tests in `tests/test_concurrency.py` (run only on PostgreSQL, skipped on SQLite). Time is controlled with `time-machine`, so tests never sleep.

## Periodic billing

`POST /api/sessions/{id}/bill/` bills one session. To bill all active sessions, run every minute from cron:

```bash
python manage.py bill_active_sessions
```

## API (Token auth: `Authorization: Token <key>`)

| Method | Endpoint | Role |
| --- | --- | --- |
| POST | `/api/auth/register/` `{username, password, role, per_minute_rate?}` | any |
| POST | `/api/auth/token/` | any |
| GET | `/api/wallet/`, `/api/wallet/transactions/` | USER |
| POST | `/api/wallet/recharge/` `{amount}` | USER |
| POST | `/api/wallet/recharge/callback/` `{reference, status}` | webhook |
| POST | `/api/sessions/` | USER |
| GET | `/api/sessions/{id}/` | owner or provider |
| POST | `/api/sessions/{id}/assign/` `{provider_id}` | USER (owner) |
| POST | `/api/sessions/{id}/accept/` | PROVIDER (assigned) |
| POST | `/api/sessions/{id}/start/` | USER (owner) |
| POST | `/api/sessions/{id}/bill/`, `/end/`, `/cancel/` | owner or provider |

Session responses include `talk_seconds` (`ended_at - started_at`), `null` until the session completes.

## Manual walkthrough (curl)

Start the server (`python manage.py runserver`). Rate is 50/min. Replace `<...>` with values from earlier responses.
This flow was run end to end against the real server (with Windows `curl.exe`; the HTTP calls are identical).

```bash
H='Content-Type: application/json'
B=http://127.0.0.1:8000

# 1. Register a USER and a PROVIDER (responses include id and token)
curl -s -X POST $B/api/auth/register/ -H "$H" -d '{"username":"alice","password":"secret123","role":"USER"}'
curl -s -X POST $B/api/auth/register/ -H "$H" -d '{"username":"dr_bob","password":"secret123","role":"PROVIDER","per_minute_rate":"50"}'

# 2. Recharge 500 (returns a reference), then call the webhook twice: credited once
curl -s -X POST $B/api/wallet/recharge/ -H "$H" -H "Authorization: Token <USER_TOKEN>" -d '{"amount":"500"}'
curl -s -X POST $B/api/wallet/recharge/callback/ -H "$H" -d '{"reference":"<REFERENCE>","status":"success"}'
curl -s -X POST $B/api/wallet/recharge/callback/ -H "$H" -d '{"reference":"<REFERENCE>","status":"success"}'
curl -s $B/api/wallet/ -H "Authorization: Token <USER_TOKEN>"                 # {"balance":"500.00"}

# 3. Create, assign, accept, start
curl -s -X POST $B/api/sessions/ -H "Authorization: Token <USER_TOKEN>"        # note "id"
curl -s -X POST $B/api/sessions/<SID>/assign/ -H "$H" -H "Authorization: Token <USER_TOKEN>" -d '{"provider_id":<PROVIDER_ID>}'
curl -s -X POST $B/api/sessions/<SID>/accept/ -H "Authorization: Token <PROVIDER_TOKEN>"
curl -s -X POST $B/api/sessions/<SID>/start/  -H "Authorization: Token <USER_TOKEN>"

# 4. Wait ~2 minutes, then bill twice: billed_minutes=2 both times, balance 400.00
curl -s -X POST $B/api/sessions/<SID>/bill/ -H "Authorization: Token <USER_TOKEN>"
curl -s -X POST $B/api/sessions/<SID>/bill/ -H "Authorization: Token <USER_TOKEN>"
curl -s $B/api/wallet/ -H "Authorization: Token <USER_TOKEN>"                 # {"balance":"400.00"}

# 5. End: status=completed, ended_by=USER, talk_seconds set, balance still 400.00
curl -s -X POST $B/api/sessions/<SID>/end/ -H "Authorization: Token <USER_TOKEN>"
curl -s $B/api/wallet/transactions/ -H "Authorization: Token <USER_TOKEN>"    # 1 CREDIT, 2 DEBIT
```

`python manage.py bill_active_sessions` bills every in-progress session (prints `Billed N active session(s).`);
running it repeatedly never double-charges a minute.

## Design

- State and ER diagrams: [docs/diagrams.md](docs/diagrams.md)
- Implementation decisions: [DECISIONS.md](DECISIONS.md)
- Logic lives in `wallet/services.py`, `consultations/services.py`, `consultations/billing.py`,
  `consultations/state_machine.py`; views are thin.

## AI tool disclosure

This project was designed and implemented with the help of Claude (Anthropic). I reviewed the code
and can explain it.
