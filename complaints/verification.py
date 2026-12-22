
import json
import os
import secrets
from datetime import timedelta
from email.utils import parseaddr
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from django.conf import settings
from django.contrib.auth.hashers import check_password, make_password
from django.db import transaction
from django.utils import timezone

from .models import ComplaintVerification


OTP_EXPIRY_MINUTES = 5
MAX_ATTEMPTS = 5
OTP_COOLDOWN_SECONDS = 60

BREVO_API_URL = "https://api.brevo.com/v3/smtp/email"


def send_otp_email(recipient, code):
    api_key = os.environ.get("BREVO_API_KEY")

    if not api_key:
        raise RuntimeError("BREVO_API_KEY is not configured.")

    sender_email = parseaddr(settings.DEFAULT_FROM_EMAIL)[1]

    if not sender_email:
        raise RuntimeError(
            "DEFAULT_FROM_EMAIL is not configured correctly."
        )

    payload = {
        "sender": {
            "name": "CampusResolve",
            "email": sender_email,
        },
        "to": [{"email": recipient}],
        "subject": "CampusResolve - Complaint Verification",
        "textContent": (
            f"Your verification code is: {code}\n\n"
            f"This code expires in {OTP_EXPIRY_MINUTES} minutes.\n"
            "Do not share this code with anyone."
        ),
    }

    request = Request(
        BREVO_API_URL,
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "accept": "application/json",
            "api-key": api_key,
            "content-type": "application/json",
        },
        method="POST",
    )

    try:
        with urlopen(request, timeout=15) as response:
            if response.status not in (200, 201, 202):
                raise RuntimeError(
                    f"Brevo returned unexpected status: {response.status}"
                )

    except HTTPError as error:
        error_body = error.read().decode(
            "utf-8", errors="replace"
        )
        raise RuntimeError(
            f"Brevo API rejected the email request "
            f"(HTTP {error.code}): {error_body}"
        ) from error

    except (URLError, TimeoutError) as error:
        raise RuntimeError(
            f"Could not connect to Brevo API: {error}"
        ) from error


def generate_verification_code(complaint):
    now = timezone.now()

    with transaction.atomic():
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
        send_otp_email(complaint.email, code)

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
