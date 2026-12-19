from django.contrib import admin
from django.urls import path

from complaints.views import (
    home,
    complaint_success,
    track_complaint,
    verify_complaint,
    complaint_status,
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
]