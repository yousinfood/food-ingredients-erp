import os
from unittest import mock

from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.test import TestCase


class EnsureDeploySuperuserTests(TestCase):
    def test_creates_superuser_when_missing(self):
        with mock.patch.dict(
            os.environ,
            {
                "DJANGO_SUPERUSER_USERNAME": "field",
                "DJANGO_SUPERUSER_PASSWORD": "secret-pass-123",
                "DJANGO_SUPERUSER_EMAIL": "field@example.com",
            },
            clear=False,
        ):
            call_command("ensure_deploy_superuser")
        user = get_user_model().objects.get(username="field")
        self.assertTrue(user.is_superuser)
        self.assertTrue(user.check_password("secret-pass-123"))

    def test_updates_password_when_user_exists(self):
        User = get_user_model()
        User.objects.create_superuser(username="field", email="a@b.com", password="old-pass-123")
        with mock.patch.dict(
            os.environ,
            {
                "DJANGO_SUPERUSER_USERNAME": "field",
                "DJANGO_SUPERUSER_PASSWORD": "new-pass-456",
                "DJANGO_SUPERUSER_EMAIL": "field@example.com",
            },
            clear=False,
        ):
            call_command("ensure_deploy_superuser")
        user = User.objects.get(username="field")
        self.assertTrue(user.check_password("new-pass-456"))
        self.assertEqual(user.email, "field@example.com")