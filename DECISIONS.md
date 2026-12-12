# Implementation decisions

| Topic | Decision | Why |
| --- | --- | --- |
| Billing model | Charge each *completed* minute (floor). Right after charging, if the wallet cannot cover the next minute, the system ends the session. | Matches the spec example (balance 40, rate 50 -> ends, wallet stays 40); the user never receives an unpaid minute. |
| Partial last minute | Not charged. | "Billable time" = completed minutes; customer-friendly. |
| 5x minimum balance | Checked only at `start`. | The spec ties it to starting. |
| Rate | `ProviderProfile.per_minute_rate`, copied to `session.per_minute_cost` at start. | "Fixed once the session starts." |
| Assignment | User creates the session, then calls `assign` with a provider id. | Keeps `unassigned` and `assign` meaningful. |
| Missed ticks | One billing pass charges all due minutes, stopping at the first unaffordable one. | A late cron run cannot overcharge or skip minutes. |
| `ended_at` on system end | `started_at + billed_minutes x 60s`. | Records the paid talk time, not when cron ran. |
| Concurrency | `select_for_update` on session then wallet (fixed order); DB constraints as backstop. | Correct under concurrent requests (row locks are a no-op on SQLite, so use Postgres for that guarantee). |
| Idempotency | Recharge: row lock + status check + unique ledger reference. Billing: `billed_minutes` advanced under lock + unique `(session, minute_index)`. | Two independent layers each. |
| Money | `Decimal`, 2 places, single currency. | No float error. |
| Auth | DRF Token authentication; `User.role` = USER or PROVIDER. | Simplest option the spec allows. |
| Errors | `{"error": code, "detail": msg}`. 400 invalid state / low balance / second active session; 403 role or ownership; 404 unknown. | Meaningful, consistent. |
| Webhook | Unauthenticated, no signature check. | Mock only; a real gateway callback would verify an HMAC. |
| `talk_seconds` | `ConsultationSession.talk_seconds` = `ended_at - started_at` in whole seconds, set whenever a session completes (user/provider end, or system end). `NULL` until then and for cancelled sessions. Migration `0002` backfills already-completed rows. | Separates real talk time from billed time: a user end at 2m10s stores 130 while billing stays 2 minutes. On system end it equals the paid time (`billed_minutes x 60`) because `ended_at` is defined that way. |
| Providers' view | Session serializer exposes billed minutes/amount, never wallet balance. | Privacy. |
