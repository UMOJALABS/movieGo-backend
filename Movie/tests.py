from datetime import time, timedelta
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from .models import Film, Genre, MaisonCinema, Reservation, Salle, Seance, UserGenrePreference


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
        self.film_action = Film.objects.create(titre="Film action")
        self.film_action.genres.add(self.genre_action)
        self.film_comedie = Film.objects.create(titre="Film comedie")
        self.film_comedie.genres.add(self.genre_comedie)
        self.date_seance = timezone.localdate() + timedelta(days=1)
        self.client = APIClient()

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
        seance.refresh_from_db()
        self.assertEqual(seance.places_disponibles, 18)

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

    def test_payment_api_is_not_exposed(self):
        self.client.force_authenticate(user=self.client_user)

        response = self.client.get("/api/paiements/")

        self.assertEqual(response.status_code, 404)
