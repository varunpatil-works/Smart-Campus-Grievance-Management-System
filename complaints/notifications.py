
import logging

from django.conf import settings
from django.core.mail import send_mail


logger = logging.getLogger(__name__)


def _safe_send_mail(subject, message, recipient):
    """
    Send an email without allowing SMTP failures to interrupt
    the main CampusResolve application workflow.
    """

    if not recipient:
        logger.warning(
            "Email notification skipped: recipient is missing."
        )
        return False

    try:
        sent = send_mail(
            subject=subject,
            message=message,
            from_email=settings.DEFAULT_FROM_EMAIL,
            recipient_list=[recipient],
            fail_silently=False,
        )

        if sent:
            logger.info(
                "Email notification sent successfully to %s.",
                recipient,
            )
            return True

        logger.warning(
            "Email notification was not sent to %s.",
            recipient,
        )
        return False

    except Exception:
        logger.exception(
            "Email notification failed for recipient %s. "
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
        f"CampusVoice: New Complaint {complaint.complaint_id}"
    )

    message = f"""
A new complaint has been submitted and assigned to you.

Complaint ID: {complaint.complaint_id}
Department: {complaint.get_department_display()}
Category: {complaint.get_category_display()}
Status: {complaint.get_status_display()}

Please log in to CampusVoice to review the complaint.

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
        f"CampusVoice: Escalated Complaint "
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

Please log in to CampusVoice to review the complaint.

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
        f"CampusVoice: New Student Follow-up "
        f"{complaint.complaint_id}"
    )

    message = f"""
A student has sent a follow-up message on a complaint
assigned to you.

Complaint ID: {complaint.complaint_id}
Department: {complaint.get_department_display()}
Category: {complaint.get_category_display()}
Status: {complaint.get_status_display()}

Please log in to CampusVoice to read and reply.

This is an automated notification.
"""

    return _safe_send_mail(
        subject,
        message,
        authority.email,
    )
