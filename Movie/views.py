import json
from decimal import Decimal
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from django.conf import settings
from django.db import transaction
from django.db.models import Count, F, Q
from django.utils import timezone
from rest_framework import serializers, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.permissions import IsAuthenticated, IsAuthenticatedOrReadOnly
from rest_framework.response import Response

from .models import Abonnement, CinemaFollow, DemandeFilm, DeviceRegistration, Film, Genre, MaisonCinema, Notification, Reservation, Salle, Seance, UserGenrePreference
from .notifications import create_trial_expiry_notification
from .permissions import AdminRolePermission, CinemaAccessPermission, ManagerOwnedDataPermission, is_admin_user
from .serializers import AbonnementSerializer, CinemaFollowSerializer, DemandeFilmSerializer, DeviceRegistrationSerializer, FilmRecommendationSerializer, FilmSerializer, GenreSerializer, MaisonCinemaSerializer, NotificationSerializer, ReservationSerializer, SalleSerializer, SeanceSerializer, UserGenrePreferenceSerializer


class ManagerOrAdminPermission(IsAuthenticated):
    def has_permission(self, request, view):
        return bool(super().has_permission(request, view) and (request.user.is_staff or request.user.role in ("gestionnaire", "admin")))


class MaisonCinemaViewSet(viewsets.ModelViewSet):
    serializer_class = MaisonCinemaSerializer
    permission_classes = (CinemaAccessPermission,)

    def get_queryset(self):
        qs = MaisonCinema.objects.select_related("gestionnaire")
        user = self.request.user
        if is_admin_user(user):
            return qs
        if user.is_authenticated and user.role == "gestionnaire":
            return qs.filter(gestionnaire=user)
        return qs.filter(actif=True)

    def perform_create(self, serializer):
        serializer.save(gestionnaire=self.request.user)


class SalleViewSet(viewsets.ModelViewSet):
    serializer_class = SalleSerializer
    permission_classes = (ManagerOwnedDataPermission,)

    def get_queryset(self):
        qs = Salle.objects.select_related("cinema")
        return qs if is_admin_user(self.request.user) else qs.filter(cinema__gestionnaire=self.request.user)


class AbonnementViewSet(viewsets.ModelViewSet):
    serializer_class = AbonnementSerializer
    permission_classes = (ManagerOwnedDataPermission,)

    def get_queryset(self):
        qs = Abonnement.objects.select_related("cinema")
        return qs if is_admin_user(self.request.user) else qs.filter(cinema__gestionnaire=self.request.user)


class FilmViewSet(viewsets.ModelViewSet):
    queryset = Film.objects.prefetch_related("genres")
    serializer_class = FilmSerializer
    permission_classes = (IsAuthenticatedOrReadOnly,)

    def get_permissions(self):
        if self.request.method not in ("GET", "HEAD", "OPTIONS"):
            return [ManagerOrAdminPermission()]
        return super().get_permissions()

    def perform_create(self, serializer):
        serializer.save(ajoute_par=self.request.user)

    @action(detail=False, methods=["get"], permission_classes=[ManagerOrAdminPermission])
    def recherche_tmdb(self, request):
        access_token = getattr(settings, "TMDB_API_READ_ACCESS_TOKEN", "")
        if not access_token:
            return Response({"detail": "La recherche TMDB n'est pas configuree."}, status=503)

        query = request.query_params.get("query", "").strip()
        if not query:
            raise ValidationError({"query": "Ce parametre est obligatoire."})

        language = request.query_params.get("language", "fr-FR")
        tmdb_url = "https://api.themoviedb.org/3/search/movie?" + urlencode({
            "query": query,
            "language": language,
            "include_adult": "false",
        })
        tmdb_request = Request(
            tmdb_url,
            headers={"Authorization": f"Bearer {access_token}", "Accept": "application/json"},
        )
        try:
            with urlopen(tmdb_request, timeout=5) as tmdb_response:
                payload = json.loads(tmdb_response.read())
        except (HTTPError, URLError, TimeoutError, json.JSONDecodeError):
            return Response({"detail": "Le service TMDB est temporairement indisponible."}, status=502)
        return Response(payload)

    @action(detail=False, methods=["get"], permission_classes=[IsAuthenticated])
    def recommandations(self, request):
        aujourd_hui = timezone.localdate()
        seances_futures = (
            Q(seances__date__gt=aujourd_hui)
            | Q(
                seances__date=aujourd_hui,
                seances__heure_debut__gte=timezone.localtime().time(),
            )
        )
        films = (
            Film.objects.annotate(
                nombre_seances_disponibles=Count(
                    "seances",
                    filter=(
                        seances_futures
                        & Q(seances__places_disponibles__gt=0)
                        & Q(seances__salle__cinema__actif=True)
                    ),
                    distinct=True,
                )
            )
            .filter(nombre_seances_disponibles__gt=0)
            .prefetch_related("genres")
        )
        preferences = {
            preference.genre_id: preference.score
            for preference in UserGenrePreference.objects.filter(utilisateur=request.user)
        }
        poids_total = sum(preferences.values())
        recommandations = []
        for film in films:
            genres_correspondants = [
                genre.nom
                for genre in film.genres.all()
                if preferences.get(genre.pk, 0) > 0
            ]
            score = (
                sum(preferences[genre.pk] for genre in film.genres.all() if genre.pk in preferences)
                / poids_total
                if poids_total
                else 0
            )
            film.score_recommandation = score
            film.genres_correspondants = genres_correspondants
            recommandations.append(film)
        recommandations.sort(
            key=lambda film: (
                -film.score_recommandation,
                -film.nombre_seances_disponibles,
                film.titre.casefold(),
            )
        )
        serializer = FilmRecommendationSerializer(
            recommandations,
            many=True,
            context=self.get_serializer_context(),
        )
        return Response(serializer.data)


class GenreViewSet(viewsets.ModelViewSet):
    queryset = Genre.objects.all()
    serializer_class = GenreSerializer
    permission_classes = (IsAuthenticatedOrReadOnly,)

    def get_permissions(self):
        if self.request.method not in ("GET", "HEAD", "OPTIONS"):
            return [AdminRolePermission()]
        return super().get_permissions()


class DemandeFilmViewSet(viewsets.ModelViewSet):
    serializer_class = DemandeFilmSerializer
    permission_classes = (IsAuthenticated,)

    def get_queryset(self):
        qs = DemandeFilm.objects.select_related("cinema", "traitee_par", "film_cree")
        return qs if is_admin_user(self.request.user) else qs.filter(cinema__gestionnaire=self.request.user)

    @action(detail=True, methods=["post"], permission_classes=[AdminRolePermission])
    @transaction.atomic
    def approuver(self, request, pk=None):
        demande = self.get_object()
        if demande.statut != DemandeFilm.Statut.EN_ATTENTE:
            raise ValidationError("Cette demande a deja ete traitee.")
        film = Film.objects.create(titre=demande.titre_propose, description=demande.description_proposee, duree=demande.duree_proposee, source=Film.Source.MANUEL, ajoute_par=request.user)
        if demande.genre_propose:
            genre, _ = Genre.objects.get_or_create(nom=demande.genre_propose.strip().title())
            film.genres.add(genre)
        demande.statut = DemandeFilm.Statut.VALIDEE
        demande.date_traitement = timezone.now()
        demande.traitee_par = request.user
        demande.film_cree = film
        demande.commentaire_admin = request.data.get("commentaire_admin", "")
        demande.save()
        return Response(self.get_serializer(demande).data)

    @action(detail=True, methods=["post"], permission_classes=[AdminRolePermission])
    def rejeter(self, request, pk=None):
        demande = self.get_object()
        if demande.statut != DemandeFilm.Statut.EN_ATTENTE:
            raise ValidationError("Cette demande a deja ete traitee.")
        demande.statut = DemandeFilm.Statut.REJETEE
        demande.date_traitement = timezone.now()
        demande.traitee_par = request.user
        demande.commentaire_admin = request.data.get("commentaire_admin", "")
        demande.save()
        return Response(self.get_serializer(demande).data)


class SeanceViewSet(viewsets.ModelViewSet):
    serializer_class = SeanceSerializer
    permission_classes = (IsAuthenticatedOrReadOnly,)

    def get_queryset(self):
        qs = Seance.objects.select_related(
            "film", "salle", "salle__cinema"
        ).prefetch_related("film__genres")
        user = self.request.user
        if is_admin_user(user):
            pass
        elif user.is_authenticated and user.role == "gestionnaire":
            qs = qs.filter(salle__cinema__gestionnaire=user)
        else:
            qs = qs.filter(salle__cinema__actif=True)
            historique = self.request.query_params.get("historique", "false").lower()
            if historique not in ("true", "false"):
                raise ValidationError({"historique": "Utilisez true ou false."})
            if historique == "true":
                qs = qs.filter(date__lt=timezone.localdate())
            else:
                qs = qs.filter(date__gte=timezone.localdate())

        params = self.request.query_params
        genre_id = params.get("genre")
        if genre_id is not None:
            if not genre_id.isdigit() or int(genre_id) < 1:
                raise ValidationError({"genre": "Fournissez un identifiant de genre valide."})
            qs = qs.filter(film__genres__id=int(genre_id))

        cinema_id = params.get("cinema")
        if cinema_id is not None:
            if not cinema_id.isdigit() or int(cinema_id) < 1:
                raise ValidationError({"cinema": "Fournissez un identifiant de cinema valide."})
            qs = qs.filter(salle__cinema_id=int(cinema_id))

        date_exacte = self._parse_date_param("date")
        date_debut = self._parse_date_param("date_debut")
        date_fin = self._parse_date_param("date_fin")
        if date_debut and date_fin and date_debut > date_fin:
            raise ValidationError({"date_fin": "La date de fin doit suivre la date de debut."})
        if date_exacte:
            qs = qs.filter(date=date_exacte)
        if date_debut:
            qs = qs.filter(date__gte=date_debut)
        if date_fin:
            qs = qs.filter(date__lte=date_fin)
        return qs.distinct()

    def _parse_date_param(self, key):
        value = self.request.query_params.get(key)
        if value is None:
            return None
        try:
            return serializers.DateField().run_validation(value)
        except ValidationError as exc:
            raise ValidationError({key: "Utilisez le format de date AAAA-MM-JJ."}) from exc

    def get_permissions(self):
        if self.request.method not in ("GET", "HEAD", "OPTIONS"):
            return [ManagerOrAdminPermission()]
        return super().get_permissions()

    def perform_create(self, serializer):
        salle = serializer.validated_data["salle"]
        seance = serializer.save(places_disponibles=salle.capacite)
        abonnes = CinemaFollow.objects.filter(cinema=salle.cinema, notifications_activees=True).values_list("utilisateur_id", flat=True)
        Notification.objects.bulk_create([
            Notification(
                utilisateur_id=user_id,
                cinema=salle.cinema,
                type="nouvelle_seance",
                titre="Nouvelle seance disponible",
                message=f"{seance.film.titre} - {seance.date} a {seance.heure_debut}",
                ressource_type=Notification.TypeRessource.SEANCE,
                ressource_id=seance.pk,
            )
            for user_id in abonnes
        ])


class ReservationViewSet(viewsets.ModelViewSet):
    serializer_class = ReservationSerializer
    permission_classes = (IsAuthenticated,)
    http_method_names = ("get", "post", "head", "options")

    def get_queryset(self):
        qs = Reservation.objects.select_related(
            "seance",
            "seance__film",
            "seance__salle",
            "seance__salle__cinema",
            "utilisateur",
        ).prefetch_related("seance__film__genres")
        user = self.request.user
        if is_admin_user(user):
            return qs
        if user.role == "gestionnaire":
            return qs.filter(seance__salle__cinema__gestionnaire=user)
        return qs.filter(utilisateur=user)

    @transaction.atomic
    def perform_create(self, serializer):
        seance = Seance.objects.select_related("salle__cinema").get(pk=serializer.validated_data["seance"].pk)
        places = serializer.validated_data["nb_places"]
        if seance.date < timezone.localdate() or not seance.salle.cinema.actif:
            raise ValidationError("Cette seance n'est plus disponible.")
        updated = Seance.objects.filter(pk=seance.pk, places_disponibles__gte=places).update(
            places_disponibles=F("places_disponibles") - places
        )
        if not updated:
            raise ValidationError({"nb_places": "Il ne reste pas assez de places."})
        frais = Decimal("0.00")
        serializer.save(
            utilisateur=self.request.user,
            prix_unitaire=seance.prix,
            frais_service=frais,
            prix_total=seance.prix * places + frais,
            devise=seance.devise,
        )

    @action(detail=True, methods=["post"])
    @transaction.atomic
    def annuler(self, request, pk=None):
        reservation = self.get_object()
        if reservation.utilisateur_id != request.user.pk and not is_admin_user(request.user):
            raise PermissionDenied("Vous ne pouvez annuler que vos reservations.")
        reservation = Reservation.objects.get(pk=reservation.pk)
        if reservation.statut == Reservation.Statut.CONFIRMEE:
            raise ValidationError("Les reservations payees ne peuvent pas etre annulees sans integration de remboursement.")
        cancelled = Reservation.objects.filter(
            pk=reservation.pk, statut=Reservation.Statut.EN_ATTENTE
        ).update(statut=Reservation.Statut.ANNULEE)
        if cancelled:
            Seance.objects.filter(pk=reservation.seance_id).update(
                places_disponibles=F("places_disponibles") + reservation.nb_places
            )
            reservation.statut = Reservation.Statut.ANNULEE
        else:
            reservation.refresh_from_db()
        return Response(self.get_serializer(reservation).data)

    @action(detail=False, methods=["post"], permission_classes=[ManagerOrAdminPermission])
    @transaction.atomic
    def valider_billet(self, request):
        reference = serializers.UUIDField().run_validation(request.data.get("reference"))
        reservation = self.get_queryset().filter(reference=reference).first()
        if reservation is None:
            raise ValidationError({"reference": "Aucun billet correspondant pour vos cinemas."})
        validated = Reservation.objects.filter(
            pk=reservation.pk,
            statut=Reservation.Statut.EN_ATTENTE,
        ).update(statut=Reservation.Statut.CONFIRMEE)
        if not validated:
            raise ValidationError({"reference": "Ce billet a deja ete valide ou annule."})
        reservation.refresh_from_db()
        return Response(self.get_serializer(reservation).data)


class NotificationViewSet(viewsets.ModelViewSet):
    serializer_class = NotificationSerializer
    permission_classes = (IsAuthenticated,)

    def list(self, request, *args, **kwargs):
        if request.user.role == "gestionnaire":
            create_trial_expiry_notification(request.user)
        return super().list(request, *args, **kwargs)

    def get_queryset(self):
        if is_admin_user(self.request.user) and self.action in ("list", "retrieve"):
            return Notification.objects.select_related("utilisateur", "cinema")
        return Notification.objects.filter(utilisateur=self.request.user).select_related("cinema")

    def get_permissions(self):
        if self.action in ("create", "destroy"):
            return [AdminRolePermission()]
        return super().get_permissions()

    @action(detail=True, methods=["post"])
    def marquer_lue(self, request, pk=None):
        notification = self.get_object()
        notification.lu = True
        notification.save(update_fields=("lu",))
        return Response(self.get_serializer(notification).data)


class CinemaFollowViewSet(viewsets.ModelViewSet):
    serializer_class = CinemaFollowSerializer
    permission_classes = (IsAuthenticated,)
    http_method_names = ("get", "post", "patch", "delete", "head", "options")

    def get_queryset(self):
        return CinemaFollow.objects.filter(utilisateur=self.request.user).select_related("cinema")

    def perform_create(self, serializer):
        serializer.save(utilisateur=self.request.user)


class UserGenrePreferenceViewSet(viewsets.ModelViewSet):
    serializer_class = UserGenrePreferenceSerializer
    permission_classes = (IsAuthenticated,)
    http_method_names = ("get", "post", "patch", "delete", "head", "options")

    def get_queryset(self):
        return UserGenrePreference.objects.filter(utilisateur=self.request.user).select_related("genre")

    def perform_create(self, serializer):
        serializer.save(utilisateur=self.request.user)


class DeviceRegistrationViewSet(viewsets.ModelViewSet):
    serializer_class = DeviceRegistrationSerializer
    permission_classes = (IsAuthenticated,)
    http_method_names = ("get", "post", "delete", "head", "options")

    def get_queryset(self):
        return DeviceRegistration.objects.filter(
            utilisateur=self.request.user
        )

    def perform_create(self, serializer):
        serializer.save(utilisateur=self.request.user)
