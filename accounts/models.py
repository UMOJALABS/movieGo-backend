from django.contrib.auth.models import AbstractUser
from django.db import models


class User(AbstractUser):
    class Role(models.TextChoices):
        CLIENT = "client", "Client"
        GESTIONNAIRE = "gestionnaire", "Gestionnaire"
        ADMIN = "admin", "Administrateur"

    username = None
    email = models.EmailField(unique=True)
    first_name = models.CharField("prénom", max_length=150, db_column="prenom", blank=True)
    last_name = models.CharField("nom", max_length=150, db_column="nom", blank=True)
    phone = models.CharField("téléphone", max_length=30, blank=True)
    role = models.CharField(max_length=20, choices=Role.choices, default=Role.CLIENT)
    latitude = models.FloatField(null=True, blank=True)
    longitude = models.FloatField(null=True, blank=True)
    date_creation = models.DateTimeField(auto_now_add=True)

    USERNAME_FIELD = "email"
    REQUIRED_FIELDS = []

    def __str__(self):
        return self.email
