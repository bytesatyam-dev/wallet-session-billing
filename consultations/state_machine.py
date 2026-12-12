"""Single source of truth for the session lifecycle."""
from common.errors import InvalidTransition

from .models import ConsultationSession as S

ST = S.Status

# action -> (allowed source states, target state)
TRANSITIONS = {
    "assign": ({ST.UNASSIGNED}, ST.ASSIGNED),
    "accept": ({ST.ASSIGNED}, ST.ACCEPTED),
    "start": ({ST.ACCEPTED}, ST.IN_PROGRESS),
    "end": ({ST.IN_PROGRESS}, ST.COMPLETED),
    "system_end": ({ST.IN_PROGRESS}, ST.COMPLETED),
    "cancel": ({ST.UNASSIGNED, ST.ASSIGNED, ST.ACCEPTED}, ST.CANCELLED),
}


def apply_transition(session: S, action: str) -> None:
    """Validate and set the new status in memory; caller saves inside its transaction."""
    allowed, target = TRANSITIONS[action]
    if session.status not in allowed:
        raise InvalidTransition(f"Cannot {action} a session in state '{session.status}'.")
    session.status = target
