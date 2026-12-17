from django.contrib import admin
from django.urls import path

from complaints.views import home, complaint_success


urlpatterns = [
    path("admin/", admin.site.urls),

    path("", home, name="home"),

    path(
        "complaint-success/",
        complaint_success,
        name="complaint_success"
    ),
]