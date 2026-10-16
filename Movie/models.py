from django.conf import settings
import uuid

from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models


class MaisonCinema(models.Model):
    nom = models.CharField(max_length=150)
    description = models.TextField(blank=True)
    photo = models.ImageField(upload_to="cinemas/", blank=True, null=True)
    adresse = models.CharField(max_length=255)
    ville = models.CharField(max_length=100)
    latitude = models.FloatField(null=True, blank=True)
    longitude = models.FloatField(null=True, blank=True)
    telephone = models.CharField(max_length=30, blank=True)
    email = models.EmailField(blank=True)
    actif = models.BooleanField(default=True)
    gestionnaire = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="cinemas",
    )

    class Meta:
        verbose_name = "maison de cinema"
        verbose_name_plural = "maisons de cinema"
        ordering = ("nom",)

    def __str__(self):
        return f"{self.nom} - {self.ville}"


class Salle(models.Model):
    cinema = models.ForeignKey(MaisonCinema, on_delete=models.CASCADE, related_name="salles")
    nom = models.CharField(max_length=100)
    capacite = models.PositiveIntegerField(validators=[MinValueValidator(1)])
    photo = models.ImageField(upload_to="salles/", blank=True, null=True)

    class Meta:
        verbose_name = "salle"
        verbose_name_plural = "salles"
        ordering = ("cinema__nom", "nom")
        constraints = [
            models.UniqueConstraint(fields=("cinema", "nom"), name="unique_room_name_per_cinema"),
        ]

    def __str__(self):
        return f"{self.nom} - {self.cinema.nom}"


class Abonnement(models.Model):
    class TypePlan(models.TextChoices):
        MENSUEL = "mensuel", "Mensuel"
        ANNUEL = "annuel", "Annuel"

    class Statut(models.TextChoices):
        ACTIF = "actif", "Actif"
        EXPIRE = "expire", "Expire"
        ANNULE = "annule", "Annule"

    cinema = models.ForeignKey(MaisonCinema, on_delete=models.CASCADE, related_name="abonnements")
    type_plan = models.CharField(max_length=10, choices=TypePlan.choices)
    prix = models.DecimalField(max_digits=10, decimal_places=2, validators=[MinValueValidator(0)])
    statut = models.CharField(max_length=10, choices=Statut.choices, default=Statut.ACTIF)
    date_debut = models.DateField()
    date_fin = models.DateField()

    class Meta:
        verbose_name = "abonnement"
        verbose_name_plural = "abonnements"
        ordering = ("-date_debut",)

    def __str__(self):
        return f"{self.get_type_plan_display()} - {self.cinema.nom} ({self.statut})"


class Film(models.Model):
    class Source(models.TextChoices):
        TMDB = "tmdb", "TMDB"
        MANUEL = "manuel", "Manuel"

    titre = models.CharField(max_length=255)
    description = models.TextField(blank=True)
    duree = models.PositiveIntegerField(help_text="Duree en minutes", null=True, blank=True)
    langue = models.CharField(max_length=50, blank=True)
    classification_age = models.CharField(max_length=30, blank=True)
    date_sortie = models.DateField(null=True, blank=True)
    affiche_url = models.URLField(blank=True)
    affiche = models.ImageField(upload_to="films/", blank=True, null=True)
    tmdb_id = models.PositiveBigIntegerField(unique=True, null=True, blank=True)
    source = models.CharField(max_length=10, choices=Source.choices, default=Source.MANUEL)
    genres = models.ManyToManyField("Genre", blank=True, related_name="films")
    ajoute_par = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="films_ajoutes")

    class Meta:
        ordering = ("titre",)

    def __str__(self):
        return self.titre


class Genre(models.Model):
    nom = models.CharField(max_length=80, unique=True)

    class Meta:
        ordering = ("nom",)

    def __str__(self):
        return self.nom


class DemandeFilm(models.Model):
    class Statut(models.TextChoices):
        EN_ATTENTE = "en_attente", "En attente"
        VALIDEE = "validee", "Validee"
        REJETEE = "rejetee", "Rejetee"

    cinema = models.ForeignKey(MaisonCinema, on_delete=models.CASCADE, related_name="demandes_films")
    titre_propose = models.CharField(max_length=255)
    description_proposee = models.TextField(blank=True)
    duree_proposee = models.PositiveIntegerField(null=True, blank=True)
    genre_propose = models.CharField(max_length=100, blank=True)
    affiche_url = models.URLField(blank=True)
    statut = models.CharField(max_length=12, choices=Statut.choices, default=Statut.EN_ATTENTE)
    date_demande = models.DateTimeField(auto_now_add=True)
    date_traitement = models.DateTimeField(null=True, blank=True)
    commentaire_admin = models.TextField(blank=True)
    traitee_par = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="demandes_films_traitees")
    film_cree = models.OneToOneField(Film, on_delete=models.SET_NULL, null=True, blank=True, related_name="demande_origine")

    class Meta:
        ordering = ("statut", "-date_demande")

    def __str__(self):
        return self.titre_propose


class Seance(models.Model):
    class Devise(models.TextChoices):
        USD = "USD", "Dollar americain"
        CDF = "CDF", "Franc congolais"

    class ModeBilletterie(models.TextChoices):
        RESERVATION_SUR_PLACE = "reservation_sur_place", "Reservation avec paiement sur place"
        LIEN_EXTERNE = "lien_externe", "Billetterie externe"

    film = models.ForeignKey(Film, on_delete=models.PROTECT, related_name="seances")
    salle = models.ForeignKey(Salle, on_delete=models.CASCADE, related_name="seances")
    date = models.DateField()
    heure_debut = models.TimeField()
    heure_fin = models.TimeField()
    prix = models.DecimalField(max_digits=10, decimal_places=2, validators=[MinValueValidator(0)])
    devise = models.CharField(max_length=3, choices=Devise.choices, default=Devise.USD)
    places_disponibles = models.PositiveIntegerField()
    mode_billetterie = models.CharField(
        max_length=24,
        choices=ModeBilletterie.choices,
        default=ModeBilletterie.RESERVATION_SUR_PLACE,
    )
    lien_billetterie = models.URLField(blank=True)

    class Meta:
        ordering = ("date", "heure_debut")
        constraints = [models.UniqueConstraint(fields=("salle", "date", "heure_debut"), name="unique_screening_start_per_room")]

    def __str__(self):
        return f"{self.film.titre} - {self.salle.cinema.nom} ({self.date} {self.heure_debut})"


class Reservation(models.Model):
    class Statut(models.TextChoices):
        EN_ATTENTE = "en_attente", "En attente"
        CONFIRMEE = "confirmee", "Confirmee"
        ANNULEE = "annulee", "Annulee"

    reference = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    utilisateur = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="reservations")
    seance = models.ForeignKey(Seance, on_delete=models.PROTECT, related_name="reservations")
    nb_places = models.PositiveIntegerField(validators=[MinValueValidator(1)])
    prix_unitaire = models.DecimalField(max_digits=10, decimal_places=2)
    frais_service = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    prix_total = models.DecimalField(max_digits=10, decimal_places=2)
    devise = models.CharField(max_length=3, choices=Seance.Devise.choices, default=Seance.Devise.USD)
    statut = models.CharField(max_length=12, choices=Statut.choices, default=Statut.EN_ATTENTE)
    date_reservation = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ("-date_reservation",)

    def __str__(self):
        return str(self.reference)


class Paiement(models.Model):
    class Type(models.TextChoices):
        ABONNEMENT = "abonnement", "Abonnement"
        BILLET = "billet", "Billet"

    class Statut(models.TextChoices):
        EN_ATTENTE = "en_attente", "En attente"
        REUSSI = "reussi", "Reussi"
        ECHOUE = "echoue", "Echoue"
        REMBOURSE = "rembourse", "Rembourse"

    type = models.CharField(max_length=12, choices=Type.choices)
    montant = models.DecimalField(max_digits=10, decimal_places=2, validators=[MinValueValidator(0)])
    statut = models.CharField(max_length=12, choices=Statut.choices, default=Statut.EN_ATTENTE)
    reference_transaction = models.CharField(max_length=255, blank=True)
    date_paiement = models.DateTimeField(auto_now_add=True)
    reservation = models.OneToOneField(Reservation, on_delete=models.PROTECT, null=True, blank=True, related_name="paiement")
    abonnement = models.OneToOneField(Abonnement, on_delete=models.PROTECT, null=True, blank=True, related_name="paiement")

    class Meta:
        ordering = ("-date_paiement",)
        constraints = [models.CheckConstraint(condition=(models.Q(reservation__isnull=False, abonnement__isnull=True) | models.Q(reservation__isnull=True, abonnement__isnull=False)), name="payment_has_exactly_one_target")]


class Notification(models.Model):
    class TypeRessource(models.TextChoices):
        CINEMA = "cinema", "Cinema"
        FILM = "film", "Film"
        SEANCE = "seance", "Seance"
        RESERVATION = "reservation", "Reservation"

    utilisateur = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="notifications")
    cinema = models.ForeignKey(MaisonCinema, on_delete=models.CASCADE, null=True, blank=True, related_name="notifications")
    type = models.CharField(max_length=50)
    titre = models.CharField(max_length=150)
    message = models.TextField()
    ressource_type = models.CharField(max_length=20, choices=TypeRessource.choices, blank=True)
    ressource_id = models.PositiveBigIntegerField(null=True, blank=True)
    lu = models.BooleanField(default=False)
    date_envoi = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ("-date_envoi",)
        constraints = [
            models.CheckConstraint(
                condition=(
                    models.Q(ressource_type="", ressource_id__isnull=True)
                    | (
                        ~models.Q(ressource_type="")
                        & models.Q(ressource_id__isnull=False)
                    )
                ),
                name="notification_resource_type_and_id_match",
            )
        ]


class CinemaFollow(models.Model):
    utilisateur = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="cinemas_suivis")
    cinema = models.ForeignKey(MaisonCinema, on_delete=models.CASCADE, related_name="abonnes")
    notifications_activees = models.BooleanField(default=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=("utilisateur", "cinema"), name="unique_cinema_follow")]


class UserGenrePreference(models.Model):
    utilisateur = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="preferences_genres")
    genre = models.ForeignKey(Genre, on_delete=models.CASCADE, related_name="preferences_utilisateurs")
    score = models.FloatField(default=0, validators=[MinValueValidator(0), MaxValueValidator(1)])

    class Meta:
        constraints = [models.UniqueConstraint(fields=("utilisateur", "genre"), name="unique_user_genre_preference")]


class DeviceRegistration(models.Model):
    class Platform(models.TextChoices):
        ANDROID = "android", "Android"
        IOS = "ios", "iOS"
        WEB = "web", "Web"

    utilisateur = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="appareils",
    )
    token = models.CharField(max_length=4096, unique=True)
    plateforme = models.CharField(max_length=10, choices=Platform.choices)
    nom_appareil = models.CharField(max_length=100, blank=True)
    actif = models.BooleanField(default=True)
    date_creation = models.DateTimeField(auto_now_add=True)
    date_modification = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ("-date_modification",)

    def __str__(self):
        return f"{self.utilisateur.email} - {self.plateforme}"
