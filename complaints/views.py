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

            complaint = form.save()

            for image in images:
                ComplaintImage.objects.create(
                    complaint=complaint,
                    image=image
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