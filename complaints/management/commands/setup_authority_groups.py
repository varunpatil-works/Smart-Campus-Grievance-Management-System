
from django.core.management.base import BaseCommand, CommandError
from django.contrib.auth.models import Group, Permission
from django.db import transaction


GROUP_NAMES = [
    "Department HOD",
    "Hostel Superintendent",
    "Canteen Manager",
    "Maintenance Officer",
    "Librarian",
    "Transport Officer",
    "Grievance Officer",
    "Principal",
]

PERMISSION_CODENAMES = [
    "view_complaint",
    "change_complaint",
    "add_complaintreply",
    "view_complaintreply",
]


class Command(BaseCommand):
    help = "Create or update CampusVoice authority groups"

    @transaction.atomic
    def handle(self, *args, **options):

        permissions = Permission.objects.filter(
            content_type__app_label="complaints",
            codename__in=PERMISSION_CODENAMES,
        )

        found = set(permissions.values_list("codename", flat=True))
        missing = set(PERMISSION_CODENAMES) - found

        if missing:
            raise CommandError(
                f"Missing permissions: {', '.join(sorted(missing))}"
            )

        for name in GROUP_NAMES:
            group, created = Group.objects.get_or_create(name=name)

            # Replace this group's permissions with the approved set.
            group.permissions.set(permissions)

            action = "Created" if created else "Updated"

            self.stdout.write(
                self.style.SUCCESS(f"{action}: {name}")
            )

        self.stdout.write(
            self.style.SUCCESS("Authority group setup completed.")
        )
