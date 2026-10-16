from datetime import timedelta

from django.contrib.auth import get_user_model
from django.core.management import BaseCommand
from django.utils import timezone

from Movie.models import Notification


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
            notification_exists = Notification.objects.filter(
                utilisateur=manager,
                type="fin_essai_paiement",
            ).exists()
            if notification_exists:
                continue

            Notification.objects.create(
                utilisateur=manager,
                type="fin_essai_paiement",
                titre="Fin prochaine de votre essai gratuit",
                message=(
                    f"Votre essai gratuit se termine le "
                    f"{timezone.localtime(manager.date_fin_essai):%d/%m/%Y}. "
                    "Le paiement n'est pas encore disponible. Nous vous informerons "
                    "des que la solution de paiement sera mise en place."
                ),
            )
            created_count += 1

        self.stdout.write(f"{created_count} notification(s) creee(s).")