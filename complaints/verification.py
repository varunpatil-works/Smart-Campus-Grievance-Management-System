import secrets
from datetime import timedelta

from django.conf import settings
from django.contrib.auth.hashers import check_password, make_password
from django.core.mail import send_mail
from django.db import transaction
from django.utils import timezone

from .models import ComplaintVerification


OTP_EXPIRY_MINUTES = 5
MAX_ATTEMPTS = 5
OTP_COOLDOWN_SECONDS = 60


def generate_verification_code(complaint):
    now = timezone.now()

    with transaction.atomic():
        # Lock the complaint row to serialize OTP requests
        complaint.__class__.objects.select_for_update().get(
            pk=complaint.pk
        )

        latest = (
            ComplaintVerification.objects
            .filter(complaint=complaint)
            .order_by("-created_at")
            .first()
        )

        if latest and latest.created_at > now - timedelta(
            seconds=OTP_COOLDOWN_SECONDS
        ):
            return None

        # Invalidate previous verification codes
        ComplaintVerification.objects.filter(
            complaint=complaint,
            is_verified=False,
        ).update(expires_at=now)

        code = f"{secrets.randbelow(1000000):06d}"

        verification = ComplaintVerification.objects.create(
            complaint=complaint,
            code_hash=make_password(code),
            expires_at=now + timedelta(
                minutes=OTP_EXPIRY_MINUTES
            ),
            attempts=0,
            is_verified=False,
        )

    try:
        send_mail(
            subject="CampusResolve - Complaint Verification",
            message=(
                f"Your verification code is: {code}\n\n"
                f"This code expires in {OTP_EXPIRY_MINUTES} minutes.\n"
                "Do not share this code."
            ),
            from_email=settings.DEFAULT_FROM_EMAIL,
            recipient_list=[complaint.email],
            fail_silently=False,
        )
    except Exception:
        verification.delete()
        raise

    return verification


def verify_code(verification, entered_code):
    with transaction.atomic():
        locked = (
            ComplaintVerification.objects
            .select_for_update()
            .get(pk=verification.pk)
        )

        if locked.is_verified:
            return False

        if timezone.now() >= locked.expires_at:
            return False

        if locked.attempts >= MAX_ATTEMPTS:
            return False

        locked.attempts += 1

        if check_password(entered_code, locked.code_hash):
            locked.is_verified = True
            locked.save(
                update_fields=["attempts", "is_verified"]
            )
            return True

        locked.save(update_fields=["attempts"])
        return False