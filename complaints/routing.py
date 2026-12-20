
from django.conf import settings
from django.contrib.auth import get_user_model


# --------------------------------------------------
# AUTHORITY ROLE MAPPING
# --------------------------------------------------

AUTHORITY_GROUPS = {
    "academic": "Department HOD",
    "hostel": "Hostel Superintendent",
    "canteen": "Canteen Manager",
    "infrastructure": "Maintenance Officer",
    "library": "Librarian",
    "transport": "Transport Officer",
    "other": "Grievance Officer",
}


# --------------------------------------------------
# REQUIRED GROUP FOR A COMPLAINT
# --------------------------------------------------

def get_required_authority_group(complaint):
    """
    Return the authority group required for this complaint.

    Escalated complaints assigned to the configured Principal
    require Principal group membership.
    """

    assigned_to = complaint.assigned_to

    if (
        assigned_to is not None
        and complaint.escalation_level > 0
        and assigned_to.username == settings.CAMPUS_ESCALATION_USERNAME
    ):
        return "Principal"

    if complaint.category == "academic":
        return "Department HOD"

    return AUTHORITY_GROUPS.get(complaint.category)


# --------------------------------------------------
# AUTHORITY ACCESS CHECK
# --------------------------------------------------

def user_can_access_complaint(user, complaint):
    """
    An authority must:
    - Be authenticated.
    - Be active staff.
    - Not be a superuser.
    - Be assigned to this complaint.
    - Belong to the required authority group.
    """

    if not user.is_authenticated:
        return False

    if not user.is_active or not user.is_staff:
        return False

    if user.is_superuser:
        return False

    if complaint.assigned_to_id != user.pk:
        return False

    required_group = get_required_authority_group(complaint)

    if not required_group:
        return False

    return user.groups.filter(
        name=required_group
    ).exists()


# --------------------------------------------------
# AUTOMATIC COMPLAINT ASSIGNMENT
# --------------------------------------------------

def get_assigned_authority(complaint):
    """
    Find the configured authority account and verify
    that it belongs to the correct authority group.
    """

    if complaint.category == "academic":
        username = settings.CAMPUS_ACADEMIC_USERS.get(
            complaint.department
        )
    else:
        username = settings.CAMPUS_AUTHORITY_USERS.get(
            complaint.category
        )

    if not username:
        return None

    User = get_user_model()

    authority = User.objects.filter(
        username=username,
        is_active=True,
        is_staff=True,
        is_superuser=False,
    ).first()

    if authority is None:
        return None

    required_group = get_required_authority_group(complaint)

    if not required_group:
        return None

    if not authority.groups.filter(
        name=required_group
    ).exists():
        return None

    return authority
