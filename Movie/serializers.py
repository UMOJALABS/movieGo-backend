from rest_framework import serializers

from django.utils import timezone

from .models import (
    Abonnement, CinemaFollow, DemandeFilm, Film, Genre, MaisonCinema,
    Notification, Reservation, Salle, Seance, UserGenrePreference,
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


class FilmRecommendationSerializer(FilmSerializer):
    score_recommandation = serializers.FloatField(read_only=True)
    genres_correspondants = serializers.ListField(
        child=serializers.CharField(),
        read_only=True,
    )

    class Meta(FilmSerializer.Meta):
        fields = (
            "id", "titre", "description", "duree", "langue",
            "classification_age", "date_sortie", "tmdb_id", "source",
            "genres", "ajoute_par", "score_recommandation",
            "genres_correspondants",
        )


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
        mode_billetterie = attrs.get(
            "mode_billetterie",
            getattr(self.instance, "mode_billetterie", Seance.ModeBilletterie.RESERVATION_SUR_PLACE),
        )
        lien_billetterie = attrs.get(
            "lien_billetterie",
            getattr(self.instance, "lien_billetterie", ""),
        )
        if not (user.is_staff or user.role == "admin") and salle and salle.cinema.gestionnaire_id != user.pk:
            raise serializers.ValidationError({"salle": "Vous ne pouvez programmer que dans vos salles."})
        if mode_billetterie == Seance.ModeBilletterie.LIEN_EXTERNE and not lien_billetterie:
            raise serializers.ValidationError({
                "lien_billetterie": "Un lien de billetterie est obligatoire pour ce mode."
            })
        if (
            mode_billetterie == Seance.ModeBilletterie.RESERVATION_SUR_PLACE
            and attrs.get("lien_billetterie")
        ):
            raise serializers.ValidationError({
                "lien_billetterie": "Ce lien ne peut etre utilise qu'avec une billetterie externe."
            })
        if (
            self.instance
            and mode_billetterie == Seance.ModeBilletterie.RESERVATION_SUR_PLACE
            and self.instance.mode_billetterie != mode_billetterie
            and "lien_billetterie" not in attrs
        ):
            attrs["lien_billetterie"] = ""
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

    def validate(self, attrs):
        seance = attrs.get("seance", getattr(self.instance, "seance", None))
        if seance and seance.mode_billetterie != Seance.ModeBilletterie.RESERVATION_SUR_PLACE:
            raise serializers.ValidationError({
                "seance": "Cette seance utilise une billetterie externe et ne peut pas etre reservee ici."
            })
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
