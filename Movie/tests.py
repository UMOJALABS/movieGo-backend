from io import BytesIO
from tempfile import TemporaryDirectory
from datetime import time, timedelta
from decimal import Decimal
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase
from django.test.utils import override_settings
from django.utils import timezone
from PIL import Image
from rest_framework.test import APIClient

from .models import (
    Abonnement,
    CinemaFollow,
    DeviceRegistration,
    Film,
    Genre,
    MaisonCinema,
    Notification,
    Reservation,
    Salle,
    Seance,
    UserGenrePreference,
)


User = get_user_model()


class MovieApiFeatureTests(TestCase):
    def setUp(self):
        self.client_user = User.objects.create_user(
            email="client@example.com",
            password="StrongPass123!",
        )
        self.manager = User.objects.create_user(
            email="manager@example.com",
            password="StrongPass123!",
            role=User.Role.GESTIONNAIRE,
        )
        self.cinema = MaisonCinema.objects.create(
            nom="Cinema Central",
            adresse="1 avenue du Cinema",
            ville="Kinshasa",
            gestionnaire=self.manager,
        )
        self.salle = Salle.objects.create(
            cinema=self.cinema,
            nom="Salle 1",
            capacite=20,
        )
        self.genre_action = Genre.objects.create(nom="Action")
        self.genre_comedie = Genre.objects.create(nom="Comedie")
        self.film_action = Film.objects.create(
            titre="Film action",
            description="Description du film",
            duree=110,
            affiche_url="https://example.com/film-action.jpg",
        )
        self.film_action.genres.add(self.genre_action)
        self.film_comedie = Film.objects.create(titre="Film comedie")
        self.film_comedie.genres.add(self.genre_comedie)
        self.date_seance = timezone.localdate() + timedelta(days=1)
        self.client = APIClient()

    def test_trial_expiry_command_notifies_once_without_creating_payment(self):
        self.manager.date_fin_essai = timezone.now() + timedelta(days=6)
        self.manager.save(update_fields=("date_fin_essai",))
        self.client.force_authenticate(user=self.manager)

        response = self.client.get("/api/notifications/")
        self.assertEqual(response.status_code, 200)
        response = self.client.get("/api/notifications/")
        self.assertEqual(response.status_code, 200)
        call_command("send_trial_expiry_notifications")

        notifications = Notification.objects.filter(
            utilisateur=self.manager,
            type="fin_essai_paiement",
        )
        self.assertEqual(notifications.count(), 1)
        self.assertIn("paiement n'est pas encore disponible", notifications.get().message)
        self.assertFalse(Abonnement.objects.exists())

    def create_seance(self, film, heure=time(18, 0), heure_fin=time(20, 0), **kwargs):
        return Seance.objects.create(
            film=film,
            salle=self.salle,
            date=self.date_seance,
            heure_debut=heure,
            heure_fin=heure_fin,
            prix=Decimal("8.50"),
            places_disponibles=self.salle.capacite,
            **kwargs,
        )

    def make_image_upload(self, filename):
        image = BytesIO()
        Image.new("RGB", (1, 1)).save(image, format="PNG")
        return SimpleUploadedFile(filename, image.getvalue(), content_type="image/png")

    def test_cinema_room_and_film_images_can_be_uploaded_and_read(self):
        self.client.force_authenticate(user=self.manager)

        with TemporaryDirectory() as media_root, override_settings(MEDIA_ROOT=media_root):
            response = self.client.patch(
                f"/api/cinemas/{self.cinema.pk}/",
                {"photo": self.make_image_upload("cinema.png")},
                format="multipart",
            )
            self.assertEqual(response.status_code, 200)
            self.assertTrue(response.data["photo"].endswith(".png"))
            self.cinema.refresh_from_db()
            self.assertTrue(self.cinema.photo.name.startswith("cinemas/"))
            self.assertTrue(self.cinema.photo.storage.exists(self.cinema.photo.name))

            response = self.client.patch(
                f"/api/salles/{self.salle.pk}/",
                {"photo": self.make_image_upload("salle.png")},
                format="multipart",
            )
            self.assertEqual(response.status_code, 200)
            self.assertTrue(response.data["photo"].endswith(".png"))
            self.salle.refresh_from_db()
            self.assertTrue(self.salle.photo.name.startswith("salles/"))
            self.assertTrue(self.salle.photo.storage.exists(self.salle.photo.name))

            response = self.client.post(
                "/api/films/",
                {
                    "titre": "Film avec affiche",
                    "tmdb_id": "987654",
                    "source": Film.Source.TMDB,
                    "affiche": self.make_image_upload("affiche.png"),
                },
                format="multipart",
            )
            self.assertEqual(response.status_code, 201)
            self.assertTrue(response.data["affiche"].endswith(".png"))
            film = Film.objects.get(pk=response.data["id"])
            self.assertTrue(film.affiche.name.startswith("films/"))
            self.assertTrue(film.affiche.storage.exists(film.affiche.name))

            seance = self.create_seance(film)
            response = self.client.get("/api/seances/")
            screening = next(item for item in response.data if item["id"] == seance.pk)
            self.assertTrue(screening["cinema_photo"].endswith(".png"))
            self.assertTrue(screening["salle_photo"].endswith(".png"))
            self.assertTrue(screening["film_details"]["affiche"].endswith(".png"))

    def test_cdf_currency_is_selected_per_screening_and_saved_on_reservation(self):
        self.client.force_authenticate(user=self.manager)
        response = self.client.post(
            "/api/seances/",
            {
                "film": self.film_action.pk,
                "salle": self.salle.pk,
                "date": self.date_seance.isoformat(),
                "heure_debut": "18:00:00",
                "heure_fin": "20:00:00",
                "prix": "25000.00",
                "devise": Seance.Devise.CDF,
            },
            format="json",
        )

        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.data["devise"], Seance.Devise.CDF)
        seance_id = response.data["id"]

        self.client.force_authenticate(user=self.client_user)
        response = self.client.post(
            "/api/reservations/",
            {"seance": seance_id, "nb_places": 2},
            format="json",
        )

        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.data["devise"], Seance.Devise.CDF)
        self.assertEqual(response.data["prix_total"], "50000.00")
        self.assertEqual(response.data["seance_details"]["devise"], Seance.Devise.CDF)
        reservation = Reservation.objects.get(pk=response.data["id"])
        self.assertEqual(reservation.devise, Seance.Devise.CDF)

        self.client.force_authenticate(user=self.manager)
        response = self.client.patch(
            f"/api/seances/{seance_id}/",
            {"devise": Seance.Devise.USD},
            format="json",
        )
        self.assertEqual(response.status_code, 400)
        self.assertIn("devise", response.data)

    def test_reservation_sur_place_decrements_stock_without_fees(self):
        seance = self.create_seance(self.film_action)
        self.client.force_authenticate(user=self.client_user)

        response = self.client.post(
            "/api/reservations/",
            {"seance": seance.pk, "nb_places": 2},
            format="json",
        )

        self.assertEqual(response.status_code, 201)
        reservation = Reservation.objects.get(pk=response.data["id"])
        self.assertEqual(reservation.prix_total, Decimal("17.00"))
        self.assertEqual(reservation.frais_service, Decimal("0.00"))
        self.assertEqual(response.data["devise"], "USD")
        self.assertEqual(
            response.data["seance_details"]["film_details"]["affiche_url"],
            "https://example.com/film-action.jpg",
        )
        self.assertEqual(response.data["seance_details"]["cinema_nom"], "Cinema Central")
        seance.refresh_from_db()
        self.assertEqual(seance.places_disponibles, 18)

    def test_manager_lists_owned_reservations_and_validates_ticket_once(self):
        seance = self.create_seance(self.film_action)
        reservation = Reservation.objects.create(
            utilisateur=self.client_user,
            seance=seance,
            nb_places=1,
            prix_unitaire=seance.prix,
            prix_total=seance.prix,
        )

        self.client.force_authenticate(user=self.manager)
        response = self.client.get("/api/reservations/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual([item["reference"] for item in response.data], [str(reservation.reference)])

        response = self.client.post(
            "/api/reservations/valider_billet/",
            {"reference": str(reservation.reference)},
            format="json",
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["statut"], Reservation.Statut.CONFIRMEE)

        response = self.client.post(
            "/api/reservations/valider_billet/",
            {"reference": str(reservation.reference)},
            format="json",
        )
        self.assertEqual(response.status_code, 400)

    def test_client_can_request_screening_history_explicitly(self):
        past_screening = Seance.objects.create(
            film=self.film_action,
            salle=self.salle,
            date=timezone.localdate() - timedelta(days=1),
            heure_debut=time(18, 0),
            heure_fin=time(20, 0),
            prix=Decimal("8.50"),
            places_disponibles=self.salle.capacite,
        )
        future_screening = self.create_seance(self.film_comedie)

        response = self.client.get("/api/seances/", {"historique": "true"})
        self.assertEqual(response.status_code, 200)
        self.assertEqual([item["id"] for item in response.data], [past_screening.pk])

        response = self.client.get("/api/seances/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual([item["id"] for item in response.data], [future_screening.pk])

    def test_screening_read_includes_film_and_cinema_without_room_endpoint(self):
        seance = self.create_seance(self.film_action)

        response = self.client.get("/api/seances/")

        self.assertEqual(response.status_code, 200)
        screening = next(item for item in response.data if item["id"] == seance.pk)
        self.assertEqual(screening["film_details"]["titre"], "Film action")
        self.assertEqual(screening["film_details"]["duree"], 110)
        self.assertEqual(screening["film_details"]["genres"][0]["nom"], "Action")
        self.assertEqual(screening["cinema_id"], self.cinema.pk)
        self.assertEqual(screening["cinema_nom"], "Cinema Central")
        self.assertEqual(screening["devise"], "USD")

    def test_subscription_response_declares_currency(self):
        Abonnement.objects.create(
            cinema=self.cinema,
            type_plan=Abonnement.TypePlan.MENSUEL,
            prix=Decimal("25.00"),
            date_debut=timezone.localdate(),
            date_fin=timezone.localdate() + timedelta(days=30),
        )
        self.client.force_authenticate(user=self.manager)

        response = self.client.get("/api/abonnements/")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data[0]["devise"], "USD")

    def test_screening_filters_by_genre_and_date_and_rejects_invalid_dates(self):
        action_seance = self.create_seance(self.film_action)
        comedy_date = self.date_seance + timedelta(days=1)
        Seance.objects.create(
            film=self.film_comedie,
            salle=self.salle,
            date=comedy_date,
            heure_debut=time(18, 0),
            heure_fin=time(20, 0),
            prix=Decimal("8.50"),
            places_disponibles=self.salle.capacite,
        )

        response = self.client.get(
            "/api/seances/",
            {"genre": self.genre_action.pk, "date": self.date_seance.isoformat()},
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual([item["id"] for item in response.data], [action_seance.pk])

        response = self.client.get("/api/seances/", {"date": "tomorrow"})
        self.assertEqual(response.status_code, 400)

    def test_published_screening_notification_links_to_screening(self):
        CinemaFollow.objects.create(
            utilisateur=self.client_user,
            cinema=self.cinema,
        )
        self.client.force_authenticate(user=self.manager)

        response = self.client.post(
            "/api/seances/",
            {
                "film": self.film_action.pk,
                "salle": self.salle.pk,
                "date": self.date_seance.isoformat(),
                "heure_debut": "18:00:00",
                "heure_fin": "20:00:00",
                "prix": "8.50",
            },
            format="json",
        )

        self.assertEqual(response.status_code, 201)
        notification = Notification.objects.get(utilisateur=self.client_user)
        self.assertEqual(notification.ressource_type, Notification.TypeRessource.SEANCE)
        self.assertEqual(notification.ressource_id, response.data["id"])

    def test_device_registration_is_private_and_reusable_by_owner(self):
        self.client.force_authenticate(user=self.client_user)
        payload = {
            "token": "fcm-registration-token",
            "plateforme": DeviceRegistration.Platform.ANDROID,
            "nom_appareil": "Pixel de test",
        }

        response = self.client.post("/api/mes-appareils/", payload, format="json")
        self.assertEqual(response.status_code, 201)
        device_id = response.data["id"]
        self.assertEqual(DeviceRegistration.objects.get().utilisateur, self.client_user)

        payload["nom_appareil"] = "Pixel mis a jour"
        response = self.client.post("/api/mes-appareils/", payload, format="json")
        self.assertEqual(response.status_code, 201)
        self.assertEqual(DeviceRegistration.objects.count(), 1)
        self.assertEqual(response.data["nom_appareil"], "Pixel mis a jour")

        self.client.force_authenticate(user=self.manager)
        response = self.client.post("/api/mes-appareils/", payload, format="json")
        self.assertEqual(response.status_code, 400)
        response = self.client.get("/api/mes-appareils/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data, [])
        response = self.client.delete(f"/api/mes-appareils/{device_id}/")
        self.assertEqual(response.status_code, 404)

    def test_external_ticketing_requires_link_and_rejects_internal_booking(self):
        self.client.force_authenticate(user=self.manager)
        payload = {
            "film": self.film_action.pk,
            "salle": self.salle.pk,
            "date": self.date_seance.isoformat(),
            "heure_debut": "18:00:00",
            "heure_fin": "20:00:00",
            "prix": "8.50",
            "mode_billetterie": Seance.ModeBilletterie.LIEN_EXTERNE,
        }
        response = self.client.post("/api/seances/", payload, format="json")
        self.assertEqual(response.status_code, 400)
        self.assertIn("lien_billetterie", response.data)

        payload["lien_billetterie"] = "https://tickets.example.com/movie"
        response = self.client.post("/api/seances/", payload, format="json")
        self.assertEqual(response.status_code, 201)
        seance_id = response.data["id"]

        self.client.force_authenticate(user=self.client_user)
        response = self.client.post(
            "/api/reservations/",
            {"seance": seance_id, "nb_places": 1},
            format="json",
        )
        self.assertEqual(response.status_code, 400)
        self.assertFalse(Reservation.objects.exists())

        self.client.force_authenticate(user=self.manager)
        response = self.client.patch(
            f"/api/seances/{seance_id}/",
            {"mode_billetterie": Seance.ModeBilletterie.RESERVATION_SUR_PLACE},
            format="json",
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["lien_billetterie"], "")

        self.client.force_authenticate(user=self.client_user)
        response = self.client.post(
            "/api/reservations/",
            {"seance": seance_id, "nb_places": 1},
            format="json",
        )
        self.assertEqual(response.status_code, 201)

    def test_recommendations_rank_matching_genres_and_only_available_films(self):
        self.create_seance(self.film_action)
        self.create_seance(
            self.film_comedie,
            heure=time(21, 0),
            heure_fin=time(23, 0),
        )
        unavailable_film = Film.objects.create(titre="Film indisponible")
        UserGenrePreference.objects.create(
            utilisateur=self.client_user,
            genre=self.genre_action,
            score=0.8,
        )
        self.client.force_authenticate(user=self.client_user)

        response = self.client.get("/api/films/recommandations/")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            [film["titre"] for film in response.data],
            ["Film action", "Film comedie"],
        )
        self.assertEqual(response.data[0]["genres_correspondants"], ["Action"])
        self.assertAlmostEqual(response.data[0]["score_recommandation"], 1.0)
        self.assertNotIn(unavailable_film.titre, [film["titre"] for film in response.data])

    @override_settings(TMDB_API_READ_ACCESS_TOKEN="server-only-token")
    @patch("Movie.views.urlopen")
    def test_tmdb_search_uses_server_token_and_proxies_results(self, mocked_urlopen):
        mocked_response = mocked_urlopen.return_value.__enter__.return_value
        mocked_response.read.return_value = b'{"results": [{"title": "Film TMDB"}]}'
        self.client.force_authenticate(user=self.manager)

        response = self.client.get("/api/films/recherche_tmdb/", {"query": "Film"})

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["results"][0]["title"], "Film TMDB")
        tmdb_request = mocked_urlopen.call_args.args[0]
        self.assertEqual(tmdb_request.get_header("Authorization"), "Bearer server-only-token")
        self.assertNotIn("server-only-token", tmdb_request.full_url)

    @override_settings(TMDB_API_READ_ACCESS_TOKEN="")
    def test_tmdb_search_reports_missing_server_configuration(self):
        self.client.force_authenticate(user=self.manager)

        response = self.client.get("/api/films/recherche_tmdb/", {"query": "Film"})

        self.assertEqual(response.status_code, 503)

    def test_payment_api_is_not_exposed(self):
        self.client.force_authenticate(user=self.client_user)

        response = self.client.get("/api/paiements/")

        self.assertEqual(response.status_code, 404)
