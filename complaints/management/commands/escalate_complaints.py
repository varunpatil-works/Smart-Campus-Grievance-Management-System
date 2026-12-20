from uuid import UUID

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from complaints.models import Complaint
from complaints.notifications import send_escalation_notification


class Command(BaseCommand):

    help = "Preview or apply complaint escalations with notifications."

    def add_arguments(self, parser):

        parser.add_argument(
            "--complaint-id",
            type=UUID,
            help="Unique ID of the complaint to process.",
        )

        parser.add_argument(
            "--apply",
            action="store_true",
            help="Apply escalation to the specified complaint.",
        )

    def handle(self, *args, **options):

        complaint_id = options["complaint_id"]
        apply_changes = options["apply"]

        if apply_changes and complaint_id is None:
            raise CommandError(
                "For safety, --apply requires --complaint-id."
            )

        User = get_user_model()

        principal = User.objects.filter(
            username=settings.CAMPUS_ESCALATION_USERNAME,
            is_active=True,
            is_staff=True,
            is_superuser=False,
        ).first()

        if principal is None:
            raise CommandError(
                "Principal account is missing or incorrectly configured."
            )
        if not principal.groups.filter(name="Principal").exists():
            raise CommandError(
                "Principal account must belong to the 'Principal' group."
            )

        now = timezone.now()

        overdue = Complaint.objects.filter(
            status="pending",
            acknowledged_at__isnull=True,
            acknowledgement_due_at__isnull=False,
            acknowledgement_due_at__lte=now,
            escalation_level=0,
            assigned_to__isnull=False,
        ).exclude(
            assigned_to=principal
        )

        if complaint_id is not None:
            overdue = overdue.filter(
                complaint_id=complaint_id
            )

        count = 0

        for complaint in overdue:

            if not apply_changes:

                self.stdout.write(
                    f"[DRY RUN] Complaint {complaint.complaint_id} "
                    f"would escalate to {principal.username}"
                )

                count += 1
                continue

            with transaction.atomic():

                updated = Complaint.objects.filter(
                    pk=complaint.pk,
                    status="pending",
                    acknowledged_at__isnull=True,
                    acknowledgement_due_at__isnull=False,
                    acknowledgement_due_at__lte=now,
                    escalation_level=0,
                    assigned_to_id=complaint.assigned_to_id,
                ).update(
                    assigned_to=principal,
                    status="escalated",
                    escalation_level=1,
                    last_escalated_at=now,
                    updated_at=now,
                )

                if updated:

                    def notify(complaint_pk=complaint.pk):
                        try:
                            updated_complaint = Complaint.objects.get(
                                pk=complaint_pk
                            )

                            send_escalation_notification(
                                updated_complaint
                            )

                            self.stdout.write(
                                self.style.SUCCESS(
                                    "Escalation notification generated."
                                )
                            )

                        except Exception as exc:
                            self.stderr.write(
                                self.style.WARNING(
                                    f"Notification failed: {exc}"
                                )
                            )

                    transaction.on_commit(notify)

            if updated:

                self.stdout.write(
                    self.style.SUCCESS(
                        f"Escalated complaint {complaint.complaint_id}"
                    )
                )

                count += 1

        mode = "Applied" if apply_changes else "Previewed"

        self.stdout.write(
            self.style.SUCCESS(
                f"{mode} {count} complaint escalation(s)."
            )
        )
