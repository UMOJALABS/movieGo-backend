import secrets
import sqlite3
from datetime import time, timedelta
from decimal import Decimal
from pathlib import Path

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.management import BaseCommand, CommandError, call_command
from django.db import connection, transaction
from django.utils import timezone

from Movie.models import (
    Abonnement,
    CinemaFollow,
    DemandeFilm,
    Film,
    Genre,
    MaisonCinema,
    Notification,
    Reservation,
    Salle,
    Seance,
    UserGenrePreference,
)


class Command(BaseCommand):
    help = "Reinitialise la base SQLite et la remplit avec des donnees de demonstration."

    def add_arguments(self, parser):
        parser.add_argument(
            "--reset",
            action="store_true",
            help="Confirme l'effacement des donnees actuelles avant le remplissage.",
        )

    def handle(self, *_args, **options):
        if _args:
            raise CommandError("Aucun argument positionnel n'est accepte.")
        if not options["reset"]:
            raise CommandError(
                "Cette commande efface les donnees existantes. Relancez avec --reset."
            )
        if not settings.DEBUG:
            raise CommandError("Cette commande est reservee a l'environnement DEBUG.")
        if connection.vendor != "sqlite":
            raise CommandError("Cette commande ne fonctionne que sur une base SQLite.")

        backup_path = self._backup_database()
        if backup_path:
            self.stdout.write(f"Sauvegarde de l'ancienne base : {backup_path}")

        call_command("migrate", interactive=False, verbosity=0)
        call_command("flush", interactive=False, verbosity=0)

        password = secrets.token_urlsafe(18)
        with transaction.atomic():
            self._create_demo_data(password)

        self.stdout.write(self.style.SUCCESS("Base MovieGo remplie avec succes."))
        self.stdout.write(f"Mot de passe temporaire commun : {password}")
        self.stdout.write("Comptes de test :")
        self.stdout.write("  Administrateur : demo.admin@moviego.cd")
        self.stdout.write("  Gestionnaire  : demo.gestionnaire@moviego.cd")
        self.stdout.write("  Client         : demo.client@moviego.cd")
        self.stdout.write("Connectez-vous via POST /api/accounts/token/.")

    def _backup_database(self):
        database_path = Path(connection.settings_dict["NAME"])
        if not database_path.is_file():
            return None

        timestamp = timezone.localtime().strftime("%Y%m%d-%H%M%S")
        backup_path = database_path.with_name(
            f"{database_path.stem}-backup-{timestamp}{database_path.suffix}"
        )
        connection.ensure_connection()
        with sqlite3.connect(backup_path) as backup_connection:
            connection.connection.backup(backup_connection)
        return backup_path

    def _create_demo_data(self, password):
        User = get_user_model()
        admin = User.objects.create_superuser(
            email="demo.admin@moviego.cd",
            password=password,
            first_name="Admin",
            last_name="MovieGo",
        )
        manager = User.objects.create_user(
            email="demo.gestionnaire@moviego.cd",
            password=password,
            first_name="Amina",
            last_name="Kabeya",
            phone="+243900000001",
            role=User.Role.GESTIONNAIRE,
        )
        client = User.objects.create_user(
            email="demo.client@moviego.cd",
            password=password,
            first_name="Junior",
            last_name="Mbuyi",
            phone="+243900000002",
            latitude=-4.325,
            longitude=15.322,
        )

        cinema_kinshasa = MaisonCinema.objects.create(
            nom="MovieGo Gombe",
            description="Complexe de cinema de demonstration au coeur de Kinshasa.",
            adresse="12 avenue du Commerce, Gombe",
            ville="Kinshasa",
            latitude=-4.303,
            longitude=15.307,
            telephone="+243900000010",
            email="gombe@moviego.cd",
            gestionnaire=manager,
        )
        cinema_lubumbashi = MaisonCinema.objects.create(
            nom="MovieGo Lubumbashi",
            description="Salle partenaire de demonstration.",
            adresse="8 avenue Lumumba",
            ville="Lubumbashi",
            latitude=-11.664,
            longitude=27.479,
            telephone="+243900000011",
            email="lubumbashi@moviego.cd",
            gestionnaire=manager,
        )

        salles = {
            "gombe_1": Salle.objects.create(
                cinema=cinema_kinshasa, nom="Salle Grand Ecran", capacite=120
            ),
            "gombe_2": Salle.objects.create(
                cinema=cinema_kinshasa, nom="Salle Studio", capacite=60
            ),
            "lubumbashi_1": Salle.objects.create(
                cinema=cinema_lubumbashi, nom="Salle Katanga", capacite=90
            ),
        }

        genre_names = (
            "Action",
            "Aventure",
            "Comedie",
            "Drame",
            "Animation",
            "Science-fiction",
            "Romance",
            "Thriller",
        )
        genres = {
            name: Genre.objects.create(nom=name)
            for name in genre_names
        }
        film_specs = (
            (
                "Le Fleuve des etoiles",
                "Une equipe remonte le fleuve pour retrouver une carte ancienne.",
                112,
                ("Aventure", "Action"),
            ),
            (
                "Kin la nuit",
                "Deux amis traversent Kinshasa pour livrer un message avant l'aube.",
                104,
                ("Drame", "Thriller"),
            ),
            (
                "Les Rires du quartier",
                "Une famille transforme une panne generale en fete improvisee.",
                96,
                ("Comedie",),
            ),
            (
                "Planete Kivu",
                "Des explorateurs decouvrent un signal venu des profondeurs du lac.",
                121,
                ("Science-fiction", "Aventure"),
            ),
            (
                "Le Petit Baobab",
                "Un jeune baobab part a la recherche de sa foret.",
                82,
                ("Animation", "Aventure"),
            ),
            (
                "Une saison a Goma",
                "Deux musiciens se retrouvent autour d'un projet oublie.",
                109,
                ("Romance", "Drame"),
            ),
            (
                "Le Dernier Tambour",
                "Un village protege un instrument transmis depuis des generations.",
                115,
                ("Drame", "Action"),
            ),
            (
                "Mission Lubumbashi",
                "Une mecanicienne prepare une course qui pourrait sauver son atelier.",
                101,
                ("Action", "Comedie"),
            ),
        )
        films = {}
        for title, description, duration, film_genres in film_specs:
            film = Film.objects.create(
                titre=title,
                description=description,
                duree=duration,
                langue="fr",
                classification_age="Tout public",
                source=Film.Source.MANUEL,
                ajoute_par=admin,
            )
            film.genres.set(genres[name] for name in film_genres)
            films[title] = film

        today = timezone.localdate()
        tomorrow = today + timedelta(days=1)
        day_after = today + timedelta(days=2)
        screenings = (
            (
                "fleuve",
                "Le Fleuve des etoiles",
                "gombe_1",
                tomorrow,
                time(16, 0),
                time(17, 52),
                "8.00",
                Seance.ModeBilletterie.RESERVATION_SUR_PLACE,
                "",
            ),
            (
                "kin_nuit",
                "Kin la nuit",
                "gombe_1",
                tomorrow,
                time(19, 0),
                time(20, 44),
                "10.00",
                Seance.ModeBilletterie.LIEN_EXTERNE,
                "https://example.com/billetterie/kin-la-nuit",
            ),
            (
                "rires",
                "Les Rires du quartier",
                "gombe_2",
                tomorrow,
                time(18, 0),
                time(19, 36),
                "6.50",
                Seance.ModeBilletterie.RESERVATION_SUR_PLACE,
                "",
            ),
            (
                "planete",
                "Planete Kivu",
                "gombe_2",
                day_after,
                time(17, 0),
                time(19, 1),
                "9.00",
                Seance.ModeBilletterie.RESERVATION_SUR_PLACE,
                "",
            ),
            (
                "baobab",
                "Le Petit Baobab",
                "lubumbashi_1",
                tomorrow,
                time(15, 0),
                time(16, 22),
                "5.00",
                Seance.ModeBilletterie.LIEN_EXTERNE,
                "https://example.com/billetterie/petit-baobab",
            ),
            (
                "saison",
                "Une saison a Goma",
                "lubumbashi_1",
                day_after,
                time(18, 0),
                time(19, 49),
                "7.50",
                Seance.ModeBilletterie.RESERVATION_SUR_PLACE,
                "",
            ),
            (
                "tambour",
                "Le Dernier Tambour",
                "gombe_1",
                day_after,
                time(16, 0),
                time(17, 55),
                "8.50",
                Seance.ModeBilletterie.RESERVATION_SUR_PLACE,
                "",
            ),
            (
                "mission",
                "Mission Lubumbashi",
                "gombe_2",
                day_after,
                time(20, 0),
                time(21, 41),
                "6.00",
                Seance.ModeBilletterie.RESERVATION_SUR_PLACE,
                "",
            ),
        )
        seances = {}
        for (
            key,
            film_title,
            room_key,
            date,
            start,
            end,
            price,
            ticketing_mode,
            ticketing_url,
        ) in screenings:
            seances[key] = Seance.objects.create(
                film=films[film_title],
                salle=salles[room_key],
                date=date,
                heure_debut=start,
                heure_fin=end,
                prix=Decimal(price),
                places_disponibles=salles[room_key].capacite,
                mode_billetterie=ticketing_mode,
                lien_billetterie=ticketing_url,
            )

        abonnements = (
            Abonnement.objects.create(
                cinema=cinema_kinshasa,
                type_plan=Abonnement.TypePlan.MENSUEL,
                prix=Decimal("75.00"),
                date_debut=today,
                date_fin=today + timedelta(days=30),
            ),
            Abonnement.objects.create(
                cinema=cinema_lubumbashi,
                type_plan=Abonnement.TypePlan.ANNUEL,
                prix=Decimal("750.00"),
                date_debut=today,
                date_fin=today + timedelta(days=365),
            ),
        )

        UserGenrePreference.objects.bulk_create(
            [
                UserGenrePreference(
                    utilisateur=client,
                    genre=genres["Action"],
                    score=0.9,
                ),
                UserGenrePreference(
                    utilisateur=client,
                    genre=genres["Aventure"],
                    score=0.8,
                ),
                UserGenrePreference(
                    utilisateur=client,
                    genre=genres["Science-fiction"],
                    score=0.6,
                ),
                UserGenrePreference(
                    utilisateur=client,
                    genre=genres["Comedie"],
                    score=0.4,
                ),
            ]
        )
        CinemaFollow.objects.bulk_create(
            [
                CinemaFollow(utilisateur=client, cinema=cinema_kinshasa),
                CinemaFollow(
                    utilisateur=client,
                    cinema=cinema_lubumbashi,
                    notifications_activees=False,
                ),
            ]
        )
        Reservation.objects.create(
            utilisateur=client,
            seance=seances["fleuve"],
            nb_places=2,
            prix_unitaire=seances["fleuve"].prix,
            prix_total=seances["fleuve"].prix * 2,
            statut=Reservation.Statut.EN_ATTENTE,
        )
        Reservation.objects.create(
            utilisateur=client,
            seance=seances["rires"],
            nb_places=1,
            prix_unitaire=seances["rires"].prix,
            prix_total=seances["rires"].prix,
            statut=Reservation.Statut.CONFIRMEE,
        )
        Seance.objects.filter(pk=seances["fleuve"].pk).update(places_disponibles=118)
        Seance.objects.filter(pk=seances["rires"].pk).update(places_disponibles=59)

        Notification.objects.create(
            utilisateur=client,
            cinema=cinema_kinshasa,
            type="nouvelle_seance",
            titre="Nouvelles seances disponibles",
            message="De nouveaux films sont programmes au MovieGo Gombe.",
        )
        DemandeFilm.objects.create(
            cinema=cinema_kinshasa,
            titre_propose="La Route des collines",
            description_proposee="Une equipe prepare un voyage vers les collines.",
            duree_proposee=98,
            genre_propose="Aventure",
            affiche_url="https://example.com/affiches/route-des-collines.jpg",
        )
        self.stdout.write(
            f"Donnees creees : {User.objects.count()} comptes, "
            f"{MaisonCinema.objects.count()} cinemas, {Salle.objects.count()} salles, "
            f"{Film.objects.count()} films, {Seance.objects.count()} seances, "
            f"{Reservation.objects.count()} reservations et "
            f"{len(abonnements)} abonnements."
        )
