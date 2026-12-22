
import json
import logging
import os
from email.utils import parseaddr
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from django.conf import settings


logger = logging.getLogger(__name__)

BREVO_API_URL = "https://api.brevo.com/v3/smtp/email"


def _safe_send_mail(subject, message, recipient):
    """
    Send an email using the Brevo HTTPS API.

    Email failures must never interrupt the main
    CampusResolve application workflow.
    """

    if not recipient:
        logger.warning(
            "Email notification skipped: recipient is missing."
        )
        return False

    api_key = os.environ.get("BREVO_API_KEY")

    if not api_key:
        logger.error(
            "Email notification failed: BREVO_API_KEY is not configured."
        )
        return False

    sender_email = parseaddr(settings.DEFAULT_FROM_EMAIL)[1]

    if not sender_email:
        logger.error(
            "Email notification failed: DEFAULT_FROM_EMAIL is invalid."
        )
        return False

    payload = {
        "sender": {
            "name": "CampusResolve",
            "email": sender_email,
        },
        "to": [
            {
                "email": recipient,
            }
        ],
        "subject": subject,
        "textContent": message,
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
                logger.error(
                    "Brevo returned unexpected HTTP status %s "
                    "for recipient %s.",
                    response.status,
                    recipient,
                )
                return False

        logger.info(
            "Email notification accepted by Brevo for %s.",
            recipient,
        )
        return True

    except HTTPError as error:
        error_body = error.read().decode(
            "utf-8",
            errors="replace",
        )

        logger.error(
            "Brevo rejected notification for %s "
            "(HTTP %s): %s",
            recipient,
            error.code,
            error_body,
        )
        return False

    except (URLError, TimeoutError, OSError):
        logger.exception(
            "Brevo connection failed for recipient %s. "
            "The main application workflow will continue.",
            recipient,
        )
        return False

    except Exception:
        logger.exception(
            "Unexpected email notification failure for %s. "
            "The main application workflow will continue.",
            recipient,
        )
        return False


def send_complaint_notification(complaint):
    """
    Notify the authority assigned to a newly submitted complaint.
    """

    authority = complaint.assigned_to

    if authority is None or not authority.email:
        logger.warning(
            "Complaint %s has no assigned authority email. "
            "Notification not sent.",
            complaint.complaint_id,
        )
        return False

    subject = (
        f"CampusResolve: New Complaint {complaint.complaint_id}"
    )

    message = f"""
A new complaint has been submitted and assigned to you.

Complaint ID: {complaint.complaint_id}
Department: {complaint.get_department_display()}
Category: {complaint.get_category_display()}
Status: {complaint.get_status_display()}

Please log in to CampusResolve to review the complaint.

This is an automated notification.
"""

    return _safe_send_mail(
        subject,
        message,
        authority.email,
    )


def send_escalation_notification(complaint):
    """
    Notify the configured escalation authority.
    """

    subject = (
        f"CampusResolve: Escalated Complaint "
        f"{complaint.complaint_id}"
    )

    message = f"""
A complaint has been escalated because its
acknowledgement deadline was missed.

Complaint ID: {complaint.complaint_id}
Department: {complaint.get_department_display()}
Category: {complaint.get_category_display()}
Status: {complaint.get_status_display()}
Escalation Level: {complaint.escalation_level}

Please log in to CampusResolve to review the complaint.

This is an automated notification.
"""

    recipient = settings.CAMPUS_ESCALATION_EMAIL

    if not recipient:
        logger.warning(
            "Escalation email is not configured for complaint %s.",
            complaint.complaint_id,
        )
        return False

    return _safe_send_mail(
        subject,
        message,
        recipient,
    )


def send_student_followup_notification(reply):
    """
    Notify the assigned authority when a student sends a follow-up.
    """

    complaint = reply.complaint
    authority = complaint.assigned_to

    if authority is None or not authority.email:
        logger.warning(
            "Assigned authority has no email address. "
            "Follow-up notification not sent for complaint %s.",
            complaint.complaint_id,
        )
        return False

    subject = (
        f"CampusResolve: New Student Follow-up "
        f"{complaint.complaint_id}"
    )

    message = f"""
A student has sent a follow-up message on a complaint
assigned to you.

Complaint ID: {complaint.complaint_id}
Department: {complaint.get_department_display()}
Category: {complaint.get_category_display()}
Status: {complaint.get_status_display()}

Please log in to CampusResolve to read and reply.

This is an automated notification.
"""

    return _safe_send_mail(
        subject,
        message,
        authority.email,
    )
