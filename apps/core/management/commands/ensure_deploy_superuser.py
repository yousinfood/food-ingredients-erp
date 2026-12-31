"""Create or update the deploy superuser from Railway / env (DJANGO_SUPERUSER_*)."""

from __future__ import annotations

import os
import sys

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand

LOG_PREFIX = "[deploy-superuser]"


def _deploy_log(message: str) -> None:
    """Railway Deploy Logs capture stderr reliably (Build Logs do not run this)."""
    print(f"{LOG_PREFIX} {message}", file=sys.stderr, flush=True)


class Command(BaseCommand):
    help = "Create or update superuser from DJANGO_SUPERUSER_USERNAME, PASSWORD, and EMAIL."

    def handle(self, *args, **options):
        _deploy_log("ensure_deploy_superuser starting")

        username = os.environ.get("DJANGO_SUPERUSER_USERNAME", "").strip()
        password = os.environ.get("DJANGO_SUPERUSER_PASSWORD", "").strip()
        email = os.environ.get("DJANGO_SUPERUSER_EMAIL", "").strip()

        if not username or not password:
            _deploy_log(
                "Skipping: set DJANGO_SUPERUSER_USERNAME and DJANGO_SUPERUSER_PASSWORD on the Web service."
            )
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
            _deploy_log(f"Created superuser: {username}")
            self.stdout.write(self.style.SUCCESS(f"Created superuser: {username}"))
            return

        if email:
            user.email = email
        user.set_password(password)
        user.is_staff = True
        user.is_superuser = True
        user.is_active = True
        fields = ["password", "is_staff", "is_superuser", "is_active"]
        if email:
            fields.append("email")
        user.save(update_fields=fields)
        _deploy_log(f"Updated superuser password: {username}")
        self.stdout.write(self.style.SUCCESS(f"Updated superuser password: {username}"))