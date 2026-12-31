"""Create (or reset) the demo admin account used for marking."""

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand


class Command(BaseCommand):
    help = (
        "Create the admin user defined by DEMO_ADMIN_USERNAME / "
        "DEMO_ADMIN_PASSWORD"
    )

    def handle(self, *args, **options):
        user, created = get_user_model().objects.get_or_create(
            username=settings.DEMO_ADMIN_USERNAME,
            defaults={"is_staff": True, "is_superuser": True},
        )
        user.is_staff = user.is_superuser = True
        user.set_password(
            settings.DEMO_ADMIN_PASSWORD
        )  # always reset the password
        user.save()
        action = "Created" if created else "Reset"
        self.stdout.write(
            self.style.SUCCESS(f"{action} admin user '{user.username}'.")
        )
