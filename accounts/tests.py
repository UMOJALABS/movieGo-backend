from datetime import timedelta
from io import BytesIO
from tempfile import TemporaryDirectory

from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase
from django.test.utils import override_settings
from django.utils.dateparse import parse_datetime
from PIL import Image
from rest_framework.test import APIClient

User = get_user_model()


class RegistrationTests(TestCase):
    registration_url = "/api/accounts/register/"

    def registration_data(self, **overrides):
        data = {
            "email": "new-user@example.com",
            "password": "StrongPass123!",
            "first_name": "Amina",
            "last_name": "Kabeya",
            "phone": "+243900000000",
        }
        data.update(overrides)
        return data

    def test_registration_defaults_to_client(self):
        response = self.client.post(self.registration_url, self.registration_data(), format="json")

        self.assertEqual(response.status_code, 201)
        user = User.objects.get(email="new-user@example.com")
        self.assertEqual(user.role, User.Role.CLIENT)

    def test_registration_can_create_manager(self):
        response = self.client.post(
            self.registration_url,
            self.registration_data(role=User.Role.GESTIONNAIRE),
            format="json",
        )

        self.assertEqual(response.status_code, 201)
        user = User.objects.get(email="new-user@example.com")
        self.assertEqual(user.role, User.Role.GESTIONNAIRE)
        self.assertIsNotNone(user.date_fin_essai)
        self.assertEqual(parse_datetime(response.data["date_fin_essai"]), user.date_fin_essai)
        self.assertLess(
            abs((user.date_fin_essai - user.date_creation - timedelta(days=30)).total_seconds()),
            5,
        )

    def test_registration_cannot_create_admin(self):
        response = self.client.post(
            self.registration_url,
            self.registration_data(role=User.Role.ADMIN),
            format="json",
        )

        self.assertEqual(response.status_code, 400)
        self.assertFalse(User.objects.filter(email="new-user@example.com").exists())

    def test_registration_accepts_profile_photo(self):
        image = BytesIO()
        Image.new("RGB", (1, 1)).save(image, format="PNG")
        upload = SimpleUploadedFile("profile.png", image.getvalue(), content_type="image/png")

        with TemporaryDirectory() as media_root, override_settings(MEDIA_ROOT=media_root):
            response = self.client.post(
                self.registration_url,
                self.registration_data(profile_photo=upload),
                format="multipart",
            )

            self.assertEqual(response.status_code, 201)
            user = User.objects.get(email="new-user@example.com")
            self.assertTrue(user.profile_photo.name.startswith("profile_photos/"))
            self.assertTrue(user.profile_photo.storage.exists(user.profile_photo.name))

    def test_profile_photo_can_be_updated(self):
        user = User.objects.create_user(email="existing-user@example.com", password="StrongPass123!")
        image = BytesIO()
        Image.new("RGB", (1, 1)).save(image, format="PNG")
        upload = SimpleUploadedFile("profile.png", image.getvalue(), content_type="image/png")
        client = APIClient()
        client.force_authenticate(user=user)

        with TemporaryDirectory() as media_root, override_settings(MEDIA_ROOT=media_root):
            response = client.patch(
                "/api/accounts/me/",
                {"profile_photo": upload},
                format="multipart",
            )

            self.assertEqual(response.status_code, 200)
            user.refresh_from_db()
            self.assertTrue(user.profile_photo.name.startswith("profile_photos/"))
            self.assertTrue(user.profile_photo.storage.exists(user.profile_photo.name))
