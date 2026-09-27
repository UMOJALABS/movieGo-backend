from django.conf import settings
from django.core.validators import MinValueValidator
from django.db import models


class MaisonCinema(models.Model):
    nom = models.CharField(max_length=150)
    description = models.TextField(blank=True)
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

