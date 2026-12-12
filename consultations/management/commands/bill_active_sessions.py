from django.core.management.base import BaseCommand

from consultations.billing import bill_all_active


class Command(BaseCommand):
    help = "Bill all in-progress sessions. Run every minute from cron."

    def handle(self, *args, **options):
        n = bill_all_active()
        self.stdout.write(f"Billed {n} active session(s).")
