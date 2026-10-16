from datetime import timedelta

from django.utils import timezone

from .models import Notification


def create_trial_expiry_notification(manager, now=None):
    now = now or timezone.now()
    trial_end = manager.date_fin_essai
    if trial_end is None or trial_end <= now or trial_end > now + timedelta(days=7):
        return False

    _, created = Notification.objects.get_or_create(
        utilisateur=manager,
        type="fin_essai_paiement",
        defaults={
            "titre": "Fin prochaine de votre essai gratuit",
            "message": (
                f"Votre essai gratuit se termine le "
                f"{timezone.localtime(trial_end):%d/%m/%Y}. "
                "Le paiement n'est pas encore disponible. Nous vous informerons "
                "des que la solution de paiement sera mise en place."
            ),
        },
    )
    return created