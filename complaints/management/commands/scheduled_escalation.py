import logging
from pathlib import Path

from django.conf import settings
from django.core.management import call_command
from django.core.management.base import BaseCommand
from django.utils import timezone

from complaints.models import Complaint


LOG_FILE = Path(settings.BASE_DIR) / "logs" / "escalation.log"
LOG_FILE.parent.mkdir(parents=True, exist_ok=True)

logger = logging.getLogger("campusresolve.escalation")
logger.setLevel(logging.INFO)
logger.propagate = False

if not logger.handlers:
    handler = logging.FileHandler(LOG_FILE, encoding="utf-8")
    handler.setFormatter(
        logging.Formatter(
            "%(asctime)s | %(levelname)s | %(message)s"
        )
    )
    logger.addHandler(handler)


class Command(BaseCommand):
    help = "Check overdue complaints safely."

    def add_arguments(self, parser):
        parser.add_argument(
            "--apply",
            action="store_true",
            help="Apply escalations. Default is dry-run.",
        )

    def handle(self, *args, **options):
        apply_changes = options["apply"]

        overdue = Complaint.objects.filter(
            status="pending",
            acknowledged_at__isnull=True,
            acknowledgement_due_at__isnull=False,
            acknowledgement_due_at__lte=timezone.now(),
            escalation_level=0,
            assigned_to__isnull=False,
        )

        complaint_ids = list(
            overdue.values_list("complaint_id", flat=True)
        )

        self.stdout.write(
            f"Found {len(complaint_ids)} overdue complaint(s)."
        )

        logger.info(
            "Scheduled escalation check found %s overdue complaints.",
            len(complaint_ids),
        )

        for complaint_id in complaint_ids:
            try:
                call_command(
                    "escalate_complaints",
                    complaint_id=complaint_id,
                    apply=apply_changes,
                )
            except Exception:
                logger.exception(
                    "Escalation check failed for complaint %s",
                    complaint_id,
                )
                raise

        mode = "APPLY" if apply_changes else "DRY RUN"

        logger.info(
            "Scheduled escalation completed in %s mode.",
            mode,
        )

        self.stdout.write(
            self.style.SUCCESS(
                f"Scheduled escalation completed in {mode} mode."
            )
        )
