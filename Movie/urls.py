from rest_framework.routers import DefaultRouter

from .views import AbonnementViewSet, CinemaFollowViewSet, DemandeFilmViewSet, DeviceRegistrationViewSet, FilmViewSet, GenreViewSet, MaisonCinemaViewSet, NotificationViewSet, ReservationViewSet, SalleViewSet, SeanceViewSet, UserGenrePreferenceViewSet

router = DefaultRouter()
router.register("cinemas", MaisonCinemaViewSet, basename="cinema")
router.register("salles", SalleViewSet, basename="salle")
router.register("abonnements", AbonnementViewSet, basename="abonnement")
router.register("films", FilmViewSet, basename="film")
router.register("genres", GenreViewSet, basename="genre")
router.register("demandes-films", DemandeFilmViewSet, basename="demande-film")
router.register("seances", SeanceViewSet, basename="seance")
router.register("reservations", ReservationViewSet, basename="reservation")
router.register("notifications", NotificationViewSet, basename="notification")
router.register("mes-suivis", CinemaFollowViewSet, basename="suivi-cinema")
router.register("mes-preferences-genres", UserGenrePreferenceViewSet, basename="preference-genre")
router.register("mes-appareils", DeviceRegistrationViewSet, basename="appareil")

urlpatterns = router.urls
