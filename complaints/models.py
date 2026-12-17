import uuid

from django.db import models


class Complaint(models.Model):

    DEPARTMENT_CHOICES = [
        ("CSE", "Computer Science"),
        ("ISE", "Information Science"),
        ("ECE", "Electronics and Communication"),
        ("ME", "Mechanical Engineering"),
        ("CE", "Civil Engineering"),
        ("OTHER", "Other"),
    ]

    CATEGORY_CHOICES = [
        ("academic", "Academic Issues"),
        ("hostel", "Hostel Issues"),
        ("canteen", "Canteen / Food"),
        ("infrastructure", "Infrastructure"),
        ("library", "Library"),
        ("transport", "Transport"),
        ("other", "Other"),
    ]

    STATUS_CHOICES = [
        ("pending", "Pending"),
        ("acknowledged", "Acknowledged"),
        ("in_progress", "In Progress"),
        ("resolved", "Resolved"),
        ("reopened", "Reopened"),
        ("escalated", "Escalated"),
    ]

    complaint_id = models.UUIDField(
        default=uuid.uuid4,
        unique=True,
        editable=False
    )

    name = models.CharField(max_length=150)

    email = models.EmailField()

    department = models.CharField(
        max_length=20,
        choices=DEPARTMENT_CHOICES
    )

    category = models.CharField(
        max_length=30,
        choices=CATEGORY_CHOICES
    )

    description = models.TextField()

    status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default="pending"
    )

    created_at = models.DateTimeField(auto_now_add=True)

    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.complaint_id} - {self.category}"


class ComplaintImage(models.Model):

    complaint = models.ForeignKey(
        Complaint,
        on_delete=models.CASCADE,
        related_name="images"
    )

    image = models.ImageField(
        upload_to="complaint_images/"
    )

    uploaded_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"Image for {self.complaint.complaint_id}"