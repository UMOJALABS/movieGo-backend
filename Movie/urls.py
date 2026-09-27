from rest_framework.routers import DefaultRouter

from .views import AbonnementViewSet, MaisonCinemaViewSet, SalleViewSet

router = DefaultRouter()
router.register("cinemas", MaisonCinemaViewSet, basename="cinema")
router.register("salles", SalleViewSet, basename="salle")
router.register("abonnements", AbonnementViewSet, basename="abonnement")

urlpatterns = router.urls
