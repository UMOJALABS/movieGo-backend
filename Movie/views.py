from decimal import Decimal
from django.db import transaction
from django.db.models import F, Q
from django.utils import timezone
from rest_framework import viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.permissions import IsAuthenticated, IsAuthenticatedOrReadOnly
from rest_framework.response import Response

from .models import Abonnement, CinemaFollow, DemandeFilm, Film, Genre, MaisonCinema, Notification, Paiement, Reservation, Salle, Seance, UserGenrePreference
from .permissions import AdminRolePermission, CinemaAccessPermission, ManagerOwnedDataPermission, is_admin_user
from .serializers import AbonnementSerializer, CinemaFollowSerializer, DemandeFilmSerializer, FilmSerializer, GenreSerializer, MaisonCinemaSerializer, NotificationSerializer, PaiementSerializer, ReservationSerializer, SalleSerializer, SeanceSerializer, UserGenrePreferenceSerializer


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
        qs = Seance.objects.select_related("film", "salle", "salle__cinema")
        user = self.request.user
        if is_admin_user(user):
            return qs
        if user.is_authenticated and user.role == "gestionnaire":
            return qs.filter(salle__cinema__gestionnaire=user)
        return qs.filter(salle__cinema__actif=True, date__gte=timezone.localdate())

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
            )
            for user_id in abonnes
        ])


class ReservationViewSet(viewsets.ModelViewSet):
    serializer_class = ReservationSerializer
    permission_classes = (IsAuthenticated,)
    http_method_names = ("get", "post", "head", "options")

    def get_queryset(self):
        qs = Reservation.objects.select_related("seance", "seance__film", "seance__salle__cinema", "utilisateur")
        return qs if is_admin_user(self.request.user) else qs.filter(utilisateur=self.request.user)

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
        frais = Decimal("0.50") * places
        serializer.save(utilisateur=self.request.user, prix_unitaire=seance.prix, frais_service=frais, prix_total=seance.prix * places + frais)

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
            Paiement.objects.filter(
                reservation=reservation, statut=Paiement.Statut.EN_ATTENTE
            ).update(statut=Paiement.Statut.ECHOUE)
            Seance.objects.filter(pk=reservation.seance_id).update(
                places_disponibles=F("places_disponibles") + reservation.nb_places
            )
            reservation.statut = Reservation.Statut.ANNULEE
        else:
            reservation.refresh_from_db()
        return Response(self.get_serializer(reservation).data)


class PaiementViewSet(viewsets.ModelViewSet):
    serializer_class = PaiementSerializer
    permission_classes = (IsAuthenticated,)

    def get_queryset(self):
        qs = Paiement.objects.select_related("reservation__utilisateur", "abonnement__cinema")
        if is_admin_user(self.request.user):
            return qs
        return qs.filter(Q(reservation__utilisateur=self.request.user) | Q(abonnement__cinema__gestionnaire=self.request.user))

    def get_permissions(self):
        if self.action == "create":
            return [IsAuthenticated()]
        if self.request.method not in ("GET", "HEAD", "OPTIONS"):
            return [AdminRolePermission()]
        return super().get_permissions()

    @transaction.atomic
    def perform_create(self, serializer):
        target = serializer.validated_data.get("reservation") or serializer.validated_data.get("abonnement")
        montant = target.prix_total if isinstance(target, Reservation) else target.prix
        paiement = serializer.save(montant=montant, statut=Paiement.Statut.EN_ATTENTE)
        if paiement.statut == Paiement.Statut.REUSSI and paiement.reservation_id:
            paiement.reservation.statut = Reservation.Statut.CONFIRMEE
            paiement.reservation.save(update_fields=("statut",))

    @transaction.atomic
    def perform_update(self, serializer):
        paiement = serializer.save()
        if paiement.statut == Paiement.Statut.REUSSI and paiement.reservation_id:
            paiement.reservation.statut = Reservation.Statut.CONFIRMEE
            paiement.reservation.save(update_fields=("statut",))
        elif paiement.statut in (Paiement.Statut.ECHOUE, Paiement.Statut.REMBOURSE) and paiement.reservation_id:
            reservation = paiement.reservation
            cancelled = Reservation.objects.filter(
                pk=reservation.pk,
                statut__in=(Reservation.Statut.EN_ATTENTE, Reservation.Statut.CONFIRMEE),
            ).update(statut=Reservation.Statut.ANNULEE)
            if cancelled and reservation.seance.date >= timezone.localdate():
                Seance.objects.filter(pk=reservation.seance_id).update(
                    places_disponibles=F("places_disponibles") + reservation.nb_places
                )


class NotificationViewSet(viewsets.ModelViewSet):
    serializer_class = NotificationSerializer
    permission_classes = (IsAuthenticated,)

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
