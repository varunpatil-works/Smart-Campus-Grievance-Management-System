
from django.contrib import admin
from django.urls import path

from complaints.views import (
    home,
    complaint_success,
    track_complaint,
    verify_complaint,
    complaint_status,
    private_complaint_image,
    database_connection_check,
)

urlpatterns = [
    path("admin/", admin.site.urls),

    path("", home, name="home"),

    path(
        "complaint-success/",
        complaint_success,
        name="complaint_success",
    ),

    path(
        "track/",
        track_complaint,
        name="track_complaint",
    ),

    path(
        "verify/",
        verify_complaint,
        name="verify_complaint",
    ),

    path(
        "status/",
        complaint_status,
        name="complaint_status",
    ),

    path(
        "complaint-image/<int:image_id>/",
        private_complaint_image,
        name="private_complaint_image",
    ),

    # Temporary endpoint for testing Render-to-Supabase connectivity
    path(
        "internal-db-check/",
        database_connection_check,
        name="database_connection_check",
    ),
]
