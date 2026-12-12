"""talk_seconds = ended_at - started_at in seconds, set whenever a session completes."""
from datetime import timedelta

import time_machine

from consultations.models import ConsultationSession

from .conftest import T0, accepted_session, recharge


def start(actor, sid):
    return actor.client.post(f"/api/sessions/{sid}/start/")


def test_talk_seconds_null_until_completed(user, provider):
    with time_machine.travel(T0, tick=False) as clock:
        recharge(user, 500)
        sid = accepted_session(user, provider)
        assert user.client.get(f"/api/sessions/{sid}/").data["talk_seconds"] is None
        start(user, sid)
        clock.shift(timedelta(minutes=1, seconds=30))
        res = user.client.post(f"/api/sessions/{sid}/bill/")
    assert res.data["status"] == "in_progress"
    assert res.data["talk_seconds"] is None


def test_talk_seconds_on_user_end_includes_partial_minute(user, provider):
    with time_machine.travel(T0, tick=False) as clock:
        recharge(user, 500)
        sid = accepted_session(user, provider)
        start(user, sid)
        clock.shift(timedelta(minutes=2, seconds=10))
        res = user.client.post(f"/api/sessions/{sid}/end/")
    assert res.data["talk_seconds"] == 130  # real talk time, even though only 2 minutes are billed
    assert res.data["billed_minutes"] == 2
    assert ConsultationSession.objects.get(pk=sid).talk_seconds == 130


def test_talk_seconds_on_provider_end(user, provider):
    with time_machine.travel(T0, tick=False) as clock:
        recharge(user, 500)
        sid = accepted_session(user, provider)
        start(user, sid)
        clock.shift(timedelta(seconds=45))
        res = provider.client.post(f"/api/sessions/{sid}/end/")
    assert res.data["status"] == "completed"
    assert res.data["talk_seconds"] == 45


def test_talk_seconds_on_system_end_is_paid_time(user, provider):
    with time_machine.travel(T0, tick=False) as clock:
        recharge(user, 290)  # 5 paid minutes, then 40 < 50
        sid = accepted_session(user, provider)
        start(user, sid)
        clock.shift(timedelta(minutes=5, seconds=5))
        res = user.client.post(f"/api/sessions/{sid}/bill/")
    assert res.data["ended_by"] == "SYSTEM"
    assert res.data["talk_seconds"] == 300  # matches ended_at = started_at + billed_minutes x 60s


def test_talk_seconds_stays_null_when_cancelled(user, provider):
    sid = accepted_session(user, provider)
    res = user.client.post(f"/api/sessions/{sid}/cancel/")
    assert res.data["status"] == "cancelled"
    assert res.data["talk_seconds"] is None
