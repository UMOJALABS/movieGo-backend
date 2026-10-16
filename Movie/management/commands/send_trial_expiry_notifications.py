from datetime import timedelta

from django.contrib.auth import get_user_model
from django.core.management import BaseCommand
from django.utils import timezone

from Movie.notifications import create_trial_expiry_notification


class Command(BaseCommand):
    help = "Cree les notifications pour les essais gestionnaire qui expirent sous sept jours."

    def handle(self, *_args, **_options):
        now = timezone.now()
        managers = get_user_model().objects.filter(
            role="gestionnaire",
            date_fin_essai__gt=now,
            date_fin_essai__lte=now + timedelta(days=7),
        )
        created_count = 0

        for manager in managers.iterator():
            created_count += create_trial_expiry_notification(manager, now=now)

        self.stdout.write(f"{created_count} notification(s) creee(s).")