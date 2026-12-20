
import uuid
from datetime import timedelta

from django.conf import settings
from django.db import models
from django.utils import timezone

from .storage.private import PrivateFileSystemStorage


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

    assigned_to = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="assigned_complaints"
    )

    # Authority acknowledgement deadline
    acknowledgement_due_at = models.DateTimeField(
        null=True,
        blank=True
    )

    # Number of escalation levels completed
    escalation_level = models.PositiveSmallIntegerField(
        default=0
    )

    # Most recent escalation timestamp
    last_escalated_at = models.DateTimeField(
        null=True,
        blank=True
    )

    # When an authority acknowledged the complaint
    acknowledged_at = models.DateTimeField(
        null=True,
        blank=True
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

    # Private storage: public image URLs are disabled.
    image = models.ImageField(
        upload_to="complaint_images/",
        storage=PrivateFileSystemStorage(),
    )

    uploaded_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"Image for {self.complaint.complaint_id}"


class ComplaintReply(models.Model):

    complaint = models.ForeignKey(
        Complaint,
        on_delete=models.CASCADE,
        related_name="replies"
    )

    author = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        null=True,
        blank=True
    )

    message = models.TextField()

    from_student = models.BooleanField(default=False)

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["created_at"]

    def __str__(self):
        return f"Reply to {self.complaint.complaint_id}"


class ComplaintVerification(models.Model):

    complaint = models.ForeignKey(
        "Complaint",
        on_delete=models.CASCADE,
        related_name="verifications"
    )

    code_hash = models.CharField(max_length=128)

    created_at = models.DateTimeField(auto_now_add=True)

    expires_at = models.DateTimeField()

    attempts = models.PositiveIntegerField(default=0)

    is_verified = models.BooleanField(default=False)

    class Meta:
        ordering = ["-created_at"]

    def is_expired(self):
        return timezone.now() >= self.expires_at

    def attempts_remaining(self):
        return max(0, 5 - self.attempts)

    def __str__(self):
        return f"Verification for {self.complaint.complaint_id}"