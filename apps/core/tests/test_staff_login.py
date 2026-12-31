from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse


class StaffLoginMiddlewareTests(TestCase):
    def setUp(self):
        User.objects.create_user(username="field", password="field-pass-123")

    def test_anonymous_search_redirects_to_login(self):
        response = self.client.get(reverse("customer_search"))
        self.assertEqual(response.status_code, 302)
        self.assertIn("/accounts/login/", response.url)

    def test_anonymous_dashboard_redirects_to_login(self):
        response = self.client.get(reverse("dashboard"))
        self.assertEqual(response.status_code, 302)

    def test_logged_in_can_open_dashboard(self):
        self.client.login(username="field", password="field-pass-123")
        response = self.client.get(reverse("dashboard"))
        self.assertEqual(response.status_code, 200)

    def test_health_stays_public(self):
        response = self.client.get(reverse("health"))
        self.assertEqual(response.status_code, 200)