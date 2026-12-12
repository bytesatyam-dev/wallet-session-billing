from django.db import migrations, models


def backfill_talk_seconds(apps, schema_editor):
    """Completed sessions that predate the field: talk_seconds = ended_at - started_at."""
    Session = apps.get_model("consultations", "ConsultationSession")
    done = Session.objects.filter(
        status="completed", started_at__isnull=False, ended_at__isnull=False
    )
    for s in done.iterator():
        s.talk_seconds = max(int((s.ended_at - s.started_at).total_seconds()), 0)
        s.save(update_fields=["talk_seconds"])


class Migration(migrations.Migration):

    dependencies = [
        ('consultations', '0001_initial'),
    ]

    operations = [
        migrations.AddField(
            model_name='consultationsession',
            name='talk_seconds',
            field=models.PositiveIntegerField(blank=True, null=True),
        ),
        migrations.RunPython(backfill_talk_seconds, migrations.RunPython.noop),
    ]
