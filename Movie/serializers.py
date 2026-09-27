from rest_framework import serializers

from django.utils import timezone

from .models import (
    Abonnement, CinemaFollow, DemandeFilm, Film, Genre, MaisonCinema,
    Notification, Paiement, Reservation, Salle, Seance, UserGenrePreference,
)


class MaisonCinemaSerializer(serializers.ModelSerializer):
    gestionnaire = serializers.PrimaryKeyRelatedField(read_only=True)

    class Meta:
        model = MaisonCinema
        fields = "__all__"
        read_only_fields = ("id", "gestionnaire")


class SalleSerializer(serializers.ModelSerializer):
    class Meta:
        model = Salle
        fields = "__all__"

    def validate_cinema(self, cinema):
        user = self.context["request"].user
        if not (user.is_staff or user.role == "admin") and cinema.gestionnaire_id != user.pk:
            raise serializers.ValidationError("Vous ne pouvez utiliser que vos propres cinemas.")
        return cinema

    def validate(self, attrs):
        cinema = attrs.get("cinema", getattr(self.instance, "cinema", None))
        nom = attrs.get("nom", getattr(self.instance, "nom", None))
        duplicates = Salle.objects.filter(cinema=cinema, nom=nom)
        if self.instance:
            duplicates = duplicates.exclude(pk=self.instance.pk)
        if duplicates.exists():
            raise serializers.ValidationError({"nom": "Cette salle existe deja dans ce cinema."})
        return attrs


class AbonnementSerializer(serializers.ModelSerializer):
    class Meta:
        model = Abonnement
        fields = "__all__"

    def validate(self, attrs):
        cinema = attrs.get("cinema", getattr(self.instance, "cinema", None))
        user = self.context["request"].user
        if cinema and not (user.is_staff or user.role == "admin") and cinema.gestionnaire_id != user.pk:
            raise serializers.ValidationError({"cinema": "Vous ne pouvez gerer que les abonnements de vos cinemas."})
        debut = attrs.get("date_debut", getattr(self.instance, "date_debut", None))
        fin = attrs.get("date_fin", getattr(self.instance, "date_fin", None))
        if debut and fin and fin < debut:
            raise serializers.ValidationError({"date_fin": "La date de fin doit etre posterieure ou egale a la date de debut."})
        return attrs


class GenreSerializer(serializers.ModelSerializer):
    class Meta:
        model = Genre
        fields = "__all__"


class FilmSerializer(serializers.ModelSerializer):
    class Meta:
        model = Film
        fields = "__all__"
        read_only_fields = ("id", "ajoute_par")

    def validate(self, attrs):
        user = self.context["request"].user
        source = attrs.get("source", getattr(self.instance, "source", Film.Source.MANUEL))
        tmdb_id = attrs.get("tmdb_id", getattr(self.instance, "tmdb_id", None))
        if not (user.is_staff or user.role == "admin") and (source != Film.Source.TMDB or not tmdb_id):
            raise serializers.ValidationError("Les gestionnaires peuvent ajouter uniquement des films provenant de TMDB.")
        if source == Film.Source.TMDB and not tmdb_id:
            raise serializers.ValidationError({"tmdb_id": "Obligatoire pour un film provenant de TMDB."})
        if source == Film.Source.MANUEL and tmdb_id:
            raise serializers.ValidationError({"tmdb_id": "Un film manuel ne doit pas avoir de tmdb_id."})
        return attrs


class DemandeFilmSerializer(serializers.ModelSerializer):
    class Meta:
        model = DemandeFilm
        fields = "__all__"
        read_only_fields = ("id", "statut", "date_demande", "date_traitement", "commentaire_admin", "traitee_par", "film_cree")

    def validate_cinema(self, cinema):
        user = self.context["request"].user
        if not (user.is_staff or user.role == "admin") and cinema.gestionnaire_id != user.pk:
            raise serializers.ValidationError("Vous ne pouvez soumettre une demande que pour vos cinémas.")
        return cinema


class SeanceSerializer(serializers.ModelSerializer):
    class Meta:
        model = Seance
        fields = "__all__"
        read_only_fields = ("id", "places_disponibles")

    def validate(self, attrs):
        request = self.context["request"]
        user = request.user
        salle = attrs.get("salle", getattr(self.instance, "salle", None))
        debut = attrs.get("heure_debut", getattr(self.instance, "heure_debut", None))
        fin = attrs.get("heure_fin", getattr(self.instance, "heure_fin", None))
        date = attrs.get("date", getattr(self.instance, "date", None))
        places = attrs.get("places_disponibles", getattr(self.instance, "places_disponibles", 0))
        if not (user.is_staff or user.role == "admin") and salle and salle.cinema.gestionnaire_id != user.pk:
            raise serializers.ValidationError({"salle": "Vous ne pouvez programmer que dans vos salles."})
        if debut and fin and fin <= debut:
            raise serializers.ValidationError({"heure_fin": "L'heure de fin doit suivre l'heure de debut."})
        if date and date < timezone.localdate():
            raise serializers.ValidationError({"date": "Une seance ne peut pas etre programmee dans le passe."})
        if salle and places > salle.capacite:
            raise serializers.ValidationError({"places_disponibles": "Le nombre de places depasse la capacite de la salle."})
        if salle and date and debut and fin:
            conflicts = Seance.objects.filter(salle=salle, date=date, heure_debut__lt=fin, heure_fin__gt=debut)
            if self.instance:
                conflicts = conflicts.exclude(pk=self.instance.pk)
            if conflicts.exists():
                raise serializers.ValidationError("Cette seance chevauche une autre seance dans la salle.")
        return attrs


class ReservationSerializer(serializers.ModelSerializer):
    class Meta:
        model = Reservation
        fields = "__all__"
        read_only_fields = ("id", "reference", "utilisateur", "prix_unitaire", "frais_service", "prix_total", "statut", "date_reservation")


class PaiementSerializer(serializers.ModelSerializer):
    class Meta:
        model = Paiement
        fields = "__all__"
        read_only_fields = ("id", "montant", "date_paiement")

    def get_fields(self):
        fields = super().get_fields()
        user = self.context["request"].user
        is_admin = user.is_staff or user.role == "admin"
        if not is_admin:
            fields["statut"].read_only = True
            fields["reference_transaction"].read_only = True
        return fields

    def validate(self, attrs):
        payment_type = attrs.get("type", getattr(self.instance, "type", None))
        reservation = attrs.get("reservation", getattr(self.instance, "reservation", None))
        abonnement = attrs.get("abonnement", getattr(self.instance, "abonnement", None))
        if (reservation is None) == (abonnement is None):
            raise serializers.ValidationError("Un paiement doit concerner soit une reservation, soit un abonnement.")
        if payment_type == Paiement.Type.BILLET and (reservation is None or abonnement is not None):
            raise serializers.ValidationError({"type": "Un paiement de billet doit etre lie a une reservation."})
        if payment_type == Paiement.Type.ABONNEMENT and (abonnement is None or reservation is not None):
            raise serializers.ValidationError({"type": "Un paiement d'abonnement doit etre lie a un abonnement."})
        user = self.context["request"].user
        if reservation and not (user.is_staff or user.role == "admin") and reservation.utilisateur_id != user.pk:
            raise serializers.ValidationError({"reservation": "Ce paiement ne peut concerner que vos reservations."})
        if abonnement and not (user.is_staff or user.role == "admin") and abonnement.cinema.gestionnaire_id != user.pk:
            raise serializers.ValidationError({"abonnement": "Vous ne pouvez payer que les abonnements de vos cinemas."})
        if reservation and reservation.statut == Reservation.Statut.ANNULEE:
            raise serializers.ValidationError({"reservation": "Une reservation annulee ne peut pas etre payee."})
        montant_cible = reservation.prix_total if reservation else abonnement.prix
        montant = attrs.get("montant", getattr(self.instance, "montant", None))
        if montant is not None and montant != montant_cible:
            raise serializers.ValidationError({"montant": "Le montant doit correspondre au montant associe."})
        return attrs


class NotificationSerializer(serializers.ModelSerializer):
    class Meta:
        model = Notification
        fields = "__all__"
        read_only_fields = ("id", "date_envoi")

    def get_fields(self):
        fields = super().get_fields()
        user = self.context["request"].user
        if not (user.is_staff or user.role == "admin"):
            for name in ("utilisateur", "cinema", "type", "titre", "message"):
                fields[name].read_only = True
        return fields


class CinemaFollowSerializer(serializers.ModelSerializer):
    class Meta:
        model = CinemaFollow
        fields = ("id", "cinema", "notifications_activees")
        read_only_fields = ("id",)

    def validate(self, attrs):
        cinema = attrs.get("cinema", getattr(self.instance, "cinema", None))
        user = self.context["request"].user
        follows = CinemaFollow.objects.filter(utilisateur=user, cinema=cinema)
        if self.instance:
            follows = follows.exclude(pk=self.instance.pk)
        if follows.exists():
            raise serializers.ValidationError({"cinema": "Vous suivez deja ce cinema."})
        return attrs


class UserGenrePreferenceSerializer(serializers.ModelSerializer):
    class Meta:
        model = UserGenrePreference
        fields = ("id", "genre", "score")
        read_only_fields = ("id",)

    def validate(self, attrs):
        genre = attrs.get("genre", getattr(self.instance, "genre", None))
        preferences = UserGenrePreference.objects.filter(utilisateur=self.context["request"].user, genre=genre)
        if self.instance:
            preferences = preferences.exclude(pk=self.instance.pk)
        if preferences.exists():
            raise serializers.ValidationError({"genre": "Une preference existe deja pour ce genre."})
        return attrs
