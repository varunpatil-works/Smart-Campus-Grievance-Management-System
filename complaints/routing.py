from django.conf import settings
from django.contrib.auth import get_user_model


def get_assigned_authority(complaint):
    """
    Find the correct authority account for a complaint.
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

    return User.objects.filter(
        username=username,
        is_active=True,
        is_staff=True,
        is_superuser=False
    ).first()