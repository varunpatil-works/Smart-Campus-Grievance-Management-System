from django.conf import settings
from django.core.mail import send_mail


def get_complaint_authority(complaint):
    """
    Determine which authority should receive a complaint.
    """

    # Academic complaints go to the relevant HOD.
    if complaint.category == "academic":

        email = settings.CAMPUS_ACADEMIC_AUTHORITIES.get(
            complaint.department
        )

        if email:
            return {
                "role": f"{complaint.department} HOD",
                "email": email,
            }

    # Other categories use category-based routing.
    authority = settings.CAMPUS_AUTHORITIES.get(
        complaint.category
    )

    if authority:
        return authority

    # Fallback when no routing rule matches.
    return {
        "role": "Grievance Cell",
        "email": "grievance@example.invalid",
    }


def send_complaint_notification(complaint):

    authority = get_complaint_authority(complaint)

    subject = (
        f"CampusResolve: New Complaint "
        f"{complaint.complaint_id}"
    )

    message = f"""
New Complaint Received

Complaint ID: {complaint.complaint_id}

Department: {complaint.get_department_display()}

Category: {complaint.get_category_display()}

Status: {complaint.get_status_display()}

Assigned Authority: {authority["role"]}

Please log in to CampusResolve to review the complaint.

This is an automated development notification.
"""

    send_mail(
        subject=subject,
        message=message,
        from_email=settings.DEFAULT_FROM_EMAIL,
        recipient_list=[authority["email"]],
    )


def send_escalation_notification(complaint):

    from django.conf import settings
    from django.core.mail import send_mail

    subject = (
        f"CampusResolve: Escalated Complaint "
        f"{complaint.complaint_id}"
    )

    message = f"""
CAMPUSRESOLVE - ESCALATION ALERT

A complaint has been escalated because its
acknowledgement deadline was missed.

Complaint ID:
{complaint.complaint_id}

Department:
{complaint.get_department_display()}

Category:
{complaint.get_category_display()}

Current Status:
{complaint.get_status_display()}

Escalation Level:
{complaint.escalation_level}

Assigned Authority:
{complaint.assigned_to.username}

Please log in to CampusResolve to review
the complaint and take appropriate action.

This is an automated development notification.
"""

    send_mail(
        subject=subject,
        message=message,
        from_email=settings.DEFAULT_FROM_EMAIL,
        recipient_list=[
            settings.CAMPUS_ESCALATION_EMAIL
        ],
    )
def send_student_followup_notification(reply):

    import logging

    from django.conf import settings
    from django.core.mail import send_mail

    complaint = reply.complaint
    authority = complaint.assigned_to

    if authority is None or not authority.email:
        logging.getLogger(__name__).warning(
            "Assigned authority has no email address; "
            "follow-up notification not sent."
        )
        return

    subject = (
        f"CampusResolve: New student follow-up on "
        f"{complaint.complaint_id}"
    )

    message = f"""
CAMPUSRESOLVE - STUDENT FOLLOW-UP

A student has sent a follow-up message on a
complaint assigned to you.

Complaint ID:
{complaint.complaint_id}

Department:
{complaint.get_department_display()}

Category:
{complaint.get_category_display()}

Current Status:
{complaint.get_status_display()}

Please log in to CampusResolve to read and reply.

This is an automated development notification.
"""

    send_mail(
        subject=subject,
        message=message,
        from_email=settings.DEFAULT_FROM_EMAIL,
        recipient_list=[authority.email],
    )