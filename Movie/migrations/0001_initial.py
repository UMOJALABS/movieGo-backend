import django.core.validators
from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):
    initial = True
    dependencies = [
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]
    operations = [
        migrations.CreateModel(
            name="MaisonCinema",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("nom", models.CharField(max_length=150)),
                ("description", models.TextField(blank=True)),
                ("adresse", models.CharField(max_length=255)),
                ("ville", models.CharField(max_length=100)),
                ("latitude", models.FloatField(blank=True, null=True)),
                ("longitude", models.FloatField(blank=True, null=True)),
                ("telephone", models.CharField(blank=True, max_length=30)),
                ("email", models.EmailField(blank=True, max_length=254)),
                ("actif", models.BooleanField(default=True)),
                ("gestionnaire", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="cinemas", to=settings.AUTH_USER_MODEL)),
            ],
            options={"verbose_name": "maison de cinéma", "verbose_name_plural": "maisons de cinéma", "ordering": ("nom",)},
        ),
        migrations.CreateModel(
            name="Salle",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("nom", models.CharField(max_length=100)),
                ("capacite", models.PositiveIntegerField(validators=[django.core.validators.MinValueValidator(1)])),
                ("cinema", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="salles", to="Movie.maisoncinema")),
            ],
            options={"verbose_name": "salle", "verbose_name_plural": "salles", "ordering": ("cinema__nom", "nom")},
        ),
        migrations.CreateModel(
            name="Abonnement",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("type_plan", models.CharField(choices=[("mensuel", "Mensuel"), ("annuel", "Annuel")], max_length=10)),
                ("prix", models.DecimalField(decimal_places=2, max_digits=10, validators=[django.core.validators.MinValueValidator(0)])),
                ("statut", models.CharField(choices=[("actif", "Actif"), ("expire", "Expiré"), ("annule", "Annulé")], default="actif", max_length=10)),
                ("date_debut", models.DateField()),
                ("date_fin", models.DateField()),
                ("cinema", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="abonnements", to="Movie.maisoncinema")),
            ],
            options={"verbose_name": "abonnement", "verbose_name_plural": "abonnements", "ordering": ("-date_debut",)},
        ),
        migrations.AddConstraint(
            model_name="salle",
            constraint=models.UniqueConstraint(fields=("cinema", "nom"), name="unique_room_name_per_cinema"),
        ),
    ]

