"""Create or update the deploy superuser from Railway / env (DJANGO_SUPERUSER_*)."""

from __future__ import annotations

import os

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand


class Command(BaseCommand):
    help = "Create or update superuser from DJANGO_SUPERUSER_USERNAME, PASSWORD, and EMAIL."

    def handle(self, *args, **options):
        username = os.environ.get("DJANGO_SUPERUSER_USERNAME", "").strip()
        password = os.environ.get("DJANGO_SUPERUSER_PASSWORD", "").strip()
        email = os.environ.get("DJANGO_SUPERUSER_EMAIL", "").strip()

        if not username or not password:
            self.stdout.write(
                "Skipping: set DJANGO_SUPERUSER_USERNAME and DJANGO_SUPERUSER_PASSWORD."
            )
            return

        User = get_user_model()
        user = User.objects.filter(username=username).first()
        if user is None:
            User.objects.create_superuser(
                username=username,
                email=email or f"{username}@deploy.local",
                password=password,
            )
            self.stdout.write(self.style.SUCCESS(f"Created superuser: {username}"))
            return

        user.set_password(password)
        if email:
            user.email = email
        user.is_staff = True
        user.is_superuser = True
        user.is_active = True
        user.save(update_fields=["password", "email", "is_staff", "is_superuser", "is_active"])
        self.stdout.write(self.style.SUCCESS(f"Updated superuser password: {username}"))