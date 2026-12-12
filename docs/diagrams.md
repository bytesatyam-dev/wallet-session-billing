# Diagrams

## Session state machine

```mermaid
stateDiagram-v2
    [*] --> unassigned
    unassigned --> assigned: assign (user)
    assigned --> accepted_by_provider: accept (provider)
    accepted_by_provider --> in_progress: start (user, balance >= 5 x rate)
    in_progress --> in_progress: bill (charge each completed minute)
    in_progress --> completed: end (user / provider)
    in_progress --> completed: system end (next minute unaffordable)
    unassigned --> cancelled: cancel
    assigned --> cancelled: cancel
    accepted_by_provider --> cancelled: cancel
    completed --> [*]
    cancelled --> [*]
```

## ER diagram

```mermaid
erDiagram
    USER ||--|| WALLET : has
    USER ||--o| PROVIDER_PROFILE : "has (providers)"
    WALLET ||--o{ WALLET_TRANSACTION : ledger
    USER ||--o{ RECHARGE : initiates
    USER ||--o{ CONSULTATION_SESSION : "books (user)"
    USER ||--o{ CONSULTATION_SESSION : "serves (provider)"
    CONSULTATION_SESSION ||--o{ BILLING_CHARGE : "one per minute"

    WALLET { decimal balance "CHECK >= 0" }
    WALLET_TRANSACTION { string reference "UNIQUE" }
    RECHARGE { uuid reference "UNIQUE" string status "pending|success|failed" }
    CONSULTATION_SESSION { string status decimal per_minute_cost int billed_minutes string ended_by string end_reason }
    BILLING_CHARGE { int minute_index "UNIQUE with session" }
```
