import logging
from datetime import timedelta

from django import forms
from django.conf import settings
from django.db import transaction
from django.shortcuts import redirect, render
from django.utils import timezone
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET, require_http_methods

from .forms import (
    ComplaintForm,
    ComplaintOTPForm,
    ComplaintTrackingForm,
)
from .models import (
    Complaint,
    ComplaintImage,
    ComplaintVerification,
)
from .notifications import send_complaint_notification
from .routing import get_assigned_authority
from .verification import generate_verification_code, verify_code


logger = logging.getLogger(__name__)


# --------------------------------------------------
# HOME PAGE AND COMPLAINT SUBMISSION
# --------------------------------------------------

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

            complaint.assigned_to = get_assigned_authority(
                complaint
            )

            complaint.acknowledgement_due_at = (
                timezone.now()
                + timedelta(
                    hours=settings.CAMPUS_ACKNOWLEDGEMENT_HOURS
                )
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


# --------------------------------------------------
# COMPLAINT SUBMISSION SUCCESS PAGE
# --------------------------------------------------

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


# --------------------------------------------------
# STUDENT COMPLAINT TRACKING
# --------------------------------------------------

@require_http_methods(["GET", "POST"])
def track_complaint(request):

    form = ComplaintTrackingForm(
        request.POST or None
    )

    if request.method == "POST" and form.is_valid():

        complaint_id = form.cleaned_data["complaint_id"]
        email = form.cleaned_data["email"]

        complaint = Complaint.objects.filter(
            complaint_id=complaint_id,
            email__iexact=email,
        ).first()

        request.session.pop(
            "pending_verification_id",
            None
        )

        request.session.pop(
            "verified_complaint_id",
            None
        )

        if complaint:

            try:
                verification = generate_verification_code(
                    complaint
                )

                if verification:
                    request.session[
                        "pending_verification_id"
                    ] = verification.pk

            except Exception:
                logger.exception(
                    "Complaint verification delivery failed."
                )

        return redirect("verify_complaint")

    return render(
        request,
        "complaints/track.html",
        {"form": form}
    )


# --------------------------------------------------
# OTP VERIFICATION
# --------------------------------------------------

@never_cache
@require_http_methods(["GET", "POST"])
def verify_complaint(request):

    verification_id = request.session.get(
        "pending_verification_id"
    )

    if not verification_id:
        return redirect("track_complaint")

    verification = (
        ComplaintVerification.objects
        .filter(
            pk=verification_id,
            is_verified=False,
            expires_at__gt=timezone.now(),
            attempts__lt=5,
        )
        .first()
    )

    if not verification:
        request.session.pop(
            "pending_verification_id",
            None
        )
        return redirect("track_complaint")

    form = ComplaintOTPForm(
        request.POST or None
    )

    if request.method == "POST" and form.is_valid():

        code = form.cleaned_data["code"]

        if verify_code(verification, code):

            complaint_id = str(
                verification.complaint.complaint_id
            )

            request.session.pop(
                "pending_verification_id",
                None
            )

            request.session.cycle_key()

            request.session[
                "verified_complaint_id"
            ] = complaint_id

            request.session.set_expiry(600)

            return redirect("complaint_status")

        form.add_error(
            "code",
            "Invalid or expired verification code."
        )

    return render(
        request,
        "complaints/verify.html",
        {"form": form}
    )


# --------------------------------------------------
# VERIFIED STUDENT COMPLAINT STATUS
# --------------------------------------------------

@never_cache
@require_GET
def complaint_status(request):

    verified_complaint_id = request.session.get(
        "verified_complaint_id"
    )

    if not verified_complaint_id:
        return redirect("track_complaint")

    complaint = Complaint.objects.filter(
        complaint_id=verified_complaint_id
    ).first()

    if not complaint:
        request.session.pop(
            "verified_complaint_id",
            None
        )
        return redirect("track_complaint")

    return render(
        request,
        "complaints/status.html",
        {"complaint": complaint}
    )