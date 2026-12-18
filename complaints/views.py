from datetime import timedelta

from django.conf import settings
from django.utils import timezone
from .routing import get_assigned_authority
from django.db import transaction
from .notifications import send_complaint_notification
from django import forms
from django.shortcuts import render, redirect

from .forms import ComplaintForm
from .models import ComplaintImage


def home(request):

    if request.method == "POST":

        form = ComplaintForm(request.POST)
        images = request.FILES.getlist("images")

        if len(images) > 3:
            form.add_error(
                None,
                "You can upload a maximum of 3 images."
            )

        for image in images:

            if image.size > 5 * 1024 * 1024:
                form.add_error(
                    None,
                    "Each image must be smaller than 5 MB."
                )
                continue

            try:
                checked_image = forms.ImageField().clean(image)

                if checked_image.image.format not in [
                    "JPEG", "PNG", "WEBP"
                ]:
                    form.add_error(
                        None,
                        "Only JPG, PNG and WebP images are allowed."
                    )

            except forms.ValidationError:
                form.add_error(
                    None,
                    "One of the uploaded files is not a valid image."
                )

        if form.is_valid():

            complaint = form.save(commit=False)

            # Automatically assign the responsible authority
            complaint.assigned_to = get_assigned_authority(
                complaint
            )

            # Set the acknowledgement deadline
            complaint.acknowledgement_due_at = (
                timezone.now()
                + timedelta(hours=settings.CAMPUS_ACKNOWLEDGEMENT_HOURS)
            )

            complaint.save()

            for image in images:
                ComplaintImage.objects.create(
                    complaint=complaint,
                    image=image
                )

            transaction.on_commit(
                lambda: send_complaint_notification(complaint)
            )

            request.session["submitted_complaint_id"] = str(
                complaint.complaint_id
            )

            return redirect("complaint_success")

    else:
        form = ComplaintForm()

    return render(
        request,
        "complaints/home.html",
        {"form": form}
    )


def complaint_success(request):

    complaint_id = request.session.pop(
        "submitted_complaint_id",
        None
    )

    if complaint_id is None:
        return redirect("home")

    return render(
        request,
        "complaints/success.html",
        {"complaint_id": complaint_id}
    )