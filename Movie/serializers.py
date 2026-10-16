from rest_framework import serializers

from django.utils import timezone

from .models import (
    Abonnement, CinemaFollow, DemandeFilm, DeviceRegistration, Film, Genre,
    MaisonCinema, Notification, Reservation, Salle, Seance, UserGenrePreference,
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
    devise = serializers.CharField(default="USD", read_only=True)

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


class FilmSummarySerializer(serializers.ModelSerializer):
    genres = GenreSerializer(many=True, read_only=True)

    class Meta:
        model = Film
        fields = (
            "id", "titre", "description", "duree", "langue",
            "classification_age", "date_sortie", "affiche_url", "affiche",
            "genres",
        )


class FilmRecommendationSerializer(FilmSerializer):
    score_recommandation = serializers.FloatField(read_only=True)
    genres_correspondants = serializers.ListField(
        child=serializers.CharField(),
        read_only=True,
    )

    class Meta(FilmSerializer.Meta):
        fields = (
            "id", "titre", "description", "duree", "langue",
            "classification_age", "date_sortie", "affiche_url", "affiche",
            "tmdb_id", "source",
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
    film_details = FilmSummarySerializer(source="film", read_only=True)
    cinema_id = serializers.IntegerField(source="salle.cinema_id", read_only=True)
    cinema_nom = serializers.CharField(source="salle.cinema.nom", read_only=True)
    cinema_ville = serializers.CharField(source="salle.cinema.ville", read_only=True)
    cinema_photo = serializers.ImageField(source="salle.cinema.photo", read_only=True)
    salle_nom = serializers.CharField(source="salle.nom", read_only=True)
    salle_photo = serializers.ImageField(source="salle.photo", read_only=True)

    class Meta:
        model = Seance
        fields = (
            "id", "film", "film_details", "salle", "salle_nom",
            "salle_photo", "cinema_id", "cinema_nom", "cinema_ville",
            "cinema_photo", "date",
            "heure_debut", "heure_fin", "prix", "devise",
            "places_disponibles", "mode_billetterie", "lien_billetterie",
        )
        read_only_fields = ("id", "places_disponibles")

    def validate(self, attrs):
        request = self.context["request"]
        user = request.user
        salle = attrs.get("salle", getattr(self.instance, "salle", None))
        debut = attrs.get("heure_debut", getattr(self.instance, "heure_debut", None))
        fin = attrs.get("heure_fin", getattr(self.instance, "heure_fin", None))
        date = attrs.get("date", getattr(self.instance, "date", None))
        devise = attrs.get("devise", getattr(self.instance, "devise", Seance.Devise.USD))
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
        if (
            self.instance
            and devise != self.instance.devise
            and self.instance.reservations.exists()
        ):
            raise serializers.ValidationError({
                "devise": "La devise ne peut pas etre modifiee apres la creation d'une reservation."
            })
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
    seance_details = serializers.SerializerMethodField()

    class Meta:
        model = Reservation
        fields = (
            "id", "reference", "utilisateur", "seance", "seance_details",
            "nb_places", "prix_unitaire", "frais_service", "prix_total",
            "devise", "statut", "date_reservation",
        )
        read_only_fields = ("id", "reference", "utilisateur", "prix_unitaire", "frais_service", "prix_total", "statut", "date_reservation")

    def get_seance_details(self, obj):
        return SeanceSerializer(obj.seance, context=self.context).data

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
            for name in (
                "utilisateur", "cinema", "type", "titre", "message",
                "ressource_type", "ressource_id",
            ):
                fields[name].read_only = True
        return fields

    def validate(self, attrs):
        resource_type = attrs.get(
            "ressource_type",
            getattr(self.instance, "ressource_type", ""),
        )
        resource_id = attrs.get(
            "ressource_id",
            getattr(self.instance, "ressource_id", None),
        )
        if bool(resource_type) != (resource_id is not None):
            raise serializers.ValidationError(
                "ressource_type et ressource_id doivent etre fournis ensemble."
            )
        if resource_type and resource_id:
            target_models = {
                Notification.TypeRessource.FILM: Film,
                Notification.TypeRessource.SEANCE: Seance,
                Notification.TypeRessource.RESERVATION: Reservation,
                Notification.TypeRessource.CINEMA: MaisonCinema,
            }
            if not target_models[resource_type].objects.filter(pk=resource_id).exists():
                raise serializers.ValidationError({
                    "ressource_id": "Cette ressource cible n'existe pas."
                })
        return attrs


class DeviceRegistrationSerializer(serializers.ModelSerializer):
    class Meta:
        model = DeviceRegistration
        fields = (
            "id", "token", "plateforme", "nom_appareil", "actif",
            "date_creation", "date_modification",
        )
        read_only_fields = ("id", "actif", "date_creation", "date_modification")
        extra_kwargs = {"token": {"validators": []}}

    def validate_token(self, token):
        existing = DeviceRegistration.objects.filter(token=token).first()
        if existing and existing.utilisateur_id != self.context["request"].user.pk:
            raise serializers.ValidationError(
                "Ce jeton est deja associe a un autre compte."
            )
        return token

    def create(self, validated_data):
        registration, _ = DeviceRegistration.objects.update_or_create(
            token=validated_data["token"],
            defaults={
                **validated_data,
                "actif": True,
            },
        )
        return registration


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
