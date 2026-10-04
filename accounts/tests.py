from django.contrib.auth import get_user_model
from django.test import TestCase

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

    def test_registration_cannot_create_admin(self):
        response = self.client.post(
            self.registration_url,
            self.registration_data(role=User.Role.ADMIN),
            format="json",
        )

        self.assertEqual(response.status_code, 400)
        self.assertFalse(User.objects.filter(email="new-user@example.com").exists())
