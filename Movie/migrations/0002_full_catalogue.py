import django.core.validators
import django.db.models.deletion
import django.utils.timezone
import uuid
from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("Movie", "0001_initial"), migrations.swappable_dependency(settings.AUTH_USER_MODEL)]
    operations = [
        migrations.CreateModel(
            name="Genre",
            fields=[("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")), ("nom", models.CharField(max_length=80, unique=True))],
            options={"ordering": ("nom",)},
        ),
        migrations.CreateModel(
            name="Film",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("titre", models.CharField(max_length=255)), ("description", models.TextField(blank=True)),
                ("duree", models.PositiveIntegerField(blank=True, help_text="Duree en minutes", null=True)),
                ("langue", models.CharField(blank=True, max_length=50)), ("classification_age", models.CharField(blank=True, max_length=30)),
                ("date_sortie", models.DateField(blank=True, null=True)), ("tmdb_id", models.PositiveBigIntegerField(blank=True, null=True, unique=True)),
                ("source", models.CharField(choices=[("tmdb", "TMDB"), ("manuel", "Manuel")], default="manuel", max_length=10)),
                ("ajoute_par", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="films_ajoutes", to=settings.AUTH_USER_MODEL)),
                ("genres", models.ManyToManyField(blank=True, related_name="films", to="Movie.genre")),
            ], options={"ordering": ("titre",)},
        ),
        migrations.CreateModel(
            name="DemandeFilm",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("titre_propose", models.CharField(max_length=255)), ("description_proposee", models.TextField(blank=True)),
                ("duree_proposee", models.PositiveIntegerField(blank=True, null=True)), ("genre_propose", models.CharField(blank=True, max_length=100)),
                ("affiche_url", models.URLField(blank=True)),
                ("statut", models.CharField(choices=[("en_attente", "En attente"), ("validee", "Validee"), ("rejetee", "Rejetee")], default="en_attente", max_length=12)),
                ("date_demande", models.DateTimeField(auto_now_add=True)), ("date_traitement", models.DateTimeField(blank=True, null=True)),
                ("commentaire_admin", models.TextField(blank=True)),
                ("cinema", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="demandes_films", to="Movie.maisoncinema")),
                ("film_cree", models.OneToOneField(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="demande_origine", to="Movie.film")),
                ("traitee_par", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="demandes_films_traitees", to=settings.AUTH_USER_MODEL)),
            ], options={"ordering": ("statut", "-date_demande")},
        ),
        migrations.CreateModel(
            name="Seance",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("date", models.DateField()), ("heure_debut", models.TimeField()), ("heure_fin", models.TimeField()),
                ("prix", models.DecimalField(decimal_places=2, max_digits=10, validators=[django.core.validators.MinValueValidator(0)])),
                ("places_disponibles", models.PositiveIntegerField()),
                ("film", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="seances", to="Movie.film")),
                ("salle", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="seances", to="Movie.salle")),
            ], options={"ordering": ("date", "heure_debut")},
        ),
        migrations.CreateModel(
            name="Reservation",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("reference", models.UUIDField(default=uuid.uuid4, editable=False, unique=True)),
                ("nb_places", models.PositiveIntegerField(validators=[django.core.validators.MinValueValidator(1)])),
                ("prix_unitaire", models.DecimalField(decimal_places=2, max_digits=10)), ("frais_service", models.DecimalField(decimal_places=2, default=0, max_digits=10)),
                ("prix_total", models.DecimalField(decimal_places=2, max_digits=10)),
                ("statut", models.CharField(choices=[("en_attente", "En attente"), ("confirmee", "Confirmee"), ("annulee", "Annulee")], default="en_attente", max_length=12)),
                ("date_reservation", models.DateTimeField(auto_now_add=True)),
                ("seance", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="reservations", to="Movie.seance")),
                ("utilisateur", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="reservations", to=settings.AUTH_USER_MODEL)),
            ], options={"ordering": ("-date_reservation",)},
        ),
        migrations.CreateModel(
            name="Paiement",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("type", models.CharField(choices=[("abonnement", "Abonnement"), ("billet", "Billet")], max_length=12)),
                ("montant", models.DecimalField(decimal_places=2, max_digits=10, validators=[django.core.validators.MinValueValidator(0)])),
                ("statut", models.CharField(choices=[("en_attente", "En attente"), ("reussi", "Reussi"), ("echoue", "Echoue"), ("rembourse", "Rembourse")], default="en_attente", max_length=12)),
                ("reference_transaction", models.CharField(blank=True, max_length=255)), ("date_paiement", models.DateTimeField(auto_now_add=True)),
                ("abonnement", models.OneToOneField(blank=True, null=True, on_delete=django.db.models.deletion.PROTECT, related_name="paiement", to="Movie.abonnement")),
                ("reservation", models.OneToOneField(blank=True, null=True, on_delete=django.db.models.deletion.PROTECT, related_name="paiement", to="Movie.reservation")),
            ], options={"ordering": ("-date_paiement",)},
        ),
        migrations.CreateModel(
            name="Notification",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("type", models.CharField(max_length=50)), ("titre", models.CharField(max_length=150)), ("message", models.TextField()),
                ("lu", models.BooleanField(default=False)), ("date_envoi", models.DateTimeField(auto_now_add=True)),
                ("cinema", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.CASCADE, related_name="notifications", to="Movie.maisoncinema")),
                ("utilisateur", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="notifications", to=settings.AUTH_USER_MODEL)),
            ], options={"ordering": ("-date_envoi",)},
        ),
        migrations.CreateModel(
            name="CinemaFollow",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("notifications_activees", models.BooleanField(default=True)),
                ("cinema", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="abonnes", to="Movie.maisoncinema")),
                ("utilisateur", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="cinemas_suivis", to=settings.AUTH_USER_MODEL)),
            ],
        ),
        migrations.CreateModel(
            name="UserGenrePreference",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("score", models.FloatField(default=0, validators=[django.core.validators.MinValueValidator(0), django.core.validators.MaxValueValidator(1)])),
                ("genre", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="preferences_utilisateurs", to="Movie.genre")),
                ("utilisateur", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="preferences_genres", to=settings.AUTH_USER_MODEL)),
            ],
        ),
        migrations.AddConstraint(model_name="seance", constraint=models.UniqueConstraint(fields=("salle", "date", "heure_debut"), name="unique_screening_start_per_room")),
        migrations.AddConstraint(model_name="paiement", constraint=models.CheckConstraint(condition=(models.Q(("reservation__isnull", False), ("abonnement__isnull", True)) | models.Q(("reservation__isnull", True), ("abonnement__isnull", False))), name="payment_has_exactly_one_target")),
        migrations.AddConstraint(model_name="cinemafollow", constraint=models.UniqueConstraint(fields=("utilisateur", "cinema"), name="unique_cinema_follow")),
        migrations.AddConstraint(model_name="usergenrepreference", constraint=models.UniqueConstraint(fields=("utilisateur", "genre"), name="unique_user_genre_preference")),
    ]
