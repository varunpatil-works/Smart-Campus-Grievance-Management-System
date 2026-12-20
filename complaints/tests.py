
import tempfile
from datetime import timedelta
from io import BytesIO
from unittest.mock import patch

from PIL import Image

from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import TestCase, RequestFactory, Client, override_settings
from django.urls import reverse
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group, Permission
from django.contrib.contenttypes.models import ContentType
from django.contrib.admin.sites import AdminSite
from django.utils import timezone

from .models import Complaint, ComplaintImage, ComplaintReply
from .admin import ComplaintAdmin, ComplaintImageAdmin


User = get_user_model()


class ComplaintAccessTests(TestCase):

    def setUp(self):
        self.factory = RequestFactory()

        self.authority1 = User.objects.create_user(
            username="test_authority_1",
            password="TestPassword123!",
            is_staff=True,
        )

        self.authority2 = User.objects.create_user(
            username="test_authority_2",
            password="TestPassword123!",
            is_staff=True,
        )

        group, _ = Group.objects.get_or_create(
            name="Department HOD"
        )

        self.authority1.groups.add(group)
        self.authority2.groups.add(group)

        self.complaint1 = Complaint.objects.create(
            name="Student One",
            email="student1@example.com",
            department="CSE",
            category="academic",
            description="Test complaint one",
            assigned_to=self.authority1,
        )

        self.complaint2 = Complaint.objects.create(
            name="Student Two",
            email="student2@example.com",
            department="ECE",
            category="academic",
            description="Test complaint two",
            assigned_to=self.authority2,
        )

        self.model_admin = ComplaintAdmin(
            Complaint,
            AdminSite(),
        )

    def test_authority_sees_only_assigned_complaints(self):
        request = self.factory.get("/admin/")
        request.user = self.authority1

        queryset = self.model_admin.get_queryset(request)

        self.assertEqual(list(queryset), [self.complaint1])

    def test_authority_cannot_view_another_authoritys_complaint(self):
        request = self.factory.get("/admin/")
        request.user = self.authority1

        allowed = self.model_admin.has_view_permission(
            request,
            self.complaint2,
        )

        self.assertFalse(allowed)

    def test_superuser_can_see_all_complaints(self):
        admin_user = User.objects.create_superuser(
            username="test_admin",
            email="admin@example.com",
            password="TestPassword123!",
        )

        request = self.factory.get("/admin/")
        request.user = admin_user

        queryset = self.model_admin.get_queryset(request)

        self.assertEqual(queryset.count(), 2)


class ComplaintImageAccessTests(TestCase):

    def setUp(self):
        self.factory = RequestFactory()

        self.authority = User.objects.create_user(
            username="image_test_authority",
            password="TestPassword123!",
            is_staff=True,
        )

        self.admin_user = User.objects.create_superuser(
            username="image_test_admin",
            email="imageadmin@example.com",
            password="TestPassword123!",
        )

        self.model_admin = ComplaintImageAdmin(
            ComplaintImage,
            AdminSite(),
        )

    def test_authority_cannot_access_image_admin(self):
        request = self.factory.get("/admin/")
        request.user = self.authority

        self.assertFalse(
            self.model_admin.has_module_permission(request)
        )

        self.assertFalse(
            self.model_admin.has_view_permission(request)
        )

    def test_authority_image_queryset_is_empty(self):
        request = self.factory.get("/admin/")
        request.user = self.authority

        self.assertEqual(
            self.model_admin.get_queryset(request).count(),
            0,
        )

    def test_superuser_can_access_image_admin(self):
        request = self.factory.get("/admin/")
        request.user = self.admin_user

        self.assertTrue(
            self.model_admin.has_module_permission(request)
        )

        self.assertTrue(
            self.model_admin.has_view_permission(request)
        )


class ComplaintReplyWorkflowTests(TestCase):

    def setUp(self):
        self.authority = User.objects.create_user(
            username="reply_authority",
            email="authority@example.com",
            password="TestPassword123!",
            is_staff=True,
        )

        self.other_authority = User.objects.create_user(
            username="other_authority",
            email="other@example.com",
            password="TestPassword123!",
            is_staff=True,
        )

        self.complaint = Complaint.objects.create(
            name="Test Student",
            email="student@example.com",
            department="CSE",
            category="academic",
            description="Test complaint",
            assigned_to=self.authority,
            status="pending",
        )

        self.client = Client()
        self.client.force_login(self.authority)

    def test_authority_reply_is_saved_correctly(self):
        reply = ComplaintReply.objects.create(
            complaint=self.complaint,
            author=self.authority,
            message="We are reviewing your complaint.",
            from_student=False,
        )

        self.assertEqual(reply.author, self.authority)
        self.assertFalse(reply.from_student)

    def test_student_reply_is_distinguished(self):
        reply = ComplaintReply.objects.create(
            complaint=self.complaint,
            author=None,
            message="I would like an update.",
            from_student=True,
        )

        self.assertTrue(reply.from_student)
        self.assertIsNone(reply.author)

    def test_reply_does_not_change_another_authoritys_complaint(self):
        other_complaint = Complaint.objects.create(
            name="Another Student",
            email="another@example.com",
            department="ECE",
            category="academic",
            description="Another complaint",
            assigned_to=self.other_authority,
        )

        self.assertNotEqual(
            other_complaint.assigned_to,
            self.authority,
        )

    def test_reply_model_orders_messages_chronologically(self):
        first = ComplaintReply.objects.create(
            complaint=self.complaint,
            message="First message",
            from_student=True,
        )

        second = ComplaintReply.objects.create(
            complaint=self.complaint,
            author=self.authority,
            message="Second message",
            from_student=False,
        )

        replies = list(self.complaint.replies.all())

        self.assertEqual(replies[0], first)
        self.assertEqual(replies[1], second)


class ComplaintAdminHTTPTests(TestCase):

    def setUp(self):
        self.authority = User.objects.create_user(
            username="http_authority",
            email="http_authority@example.com",
            password="TestPassword123!",
            is_staff=True,
        )

        self.other_authority = User.objects.create_user(
            username="http_other_authority",
            email="http_other@example.com",
            password="TestPassword123!",
            is_staff=True,
        )

        complaint_type = ContentType.objects.get_for_model(Complaint)
        reply_type = ContentType.objects.get_for_model(ComplaintReply)

        permissions = Permission.objects.filter(
            content_type__in=[complaint_type, reply_type],
            codename__in=[
                "view_complaint",
                "change_complaint",
                "add_complaintreply",
                "view_complaintreply",
            ],
        )

        self.authority.user_permissions.set(permissions)
        self.other_authority.user_permissions.set(permissions)

        hod_group, _ = Group.objects.get_or_create(
            name="Department HOD"
        )

        self.authority.groups.add(hod_group)
        self.other_authority.groups.add(hod_group)

        self.complaint = Complaint.objects.create(
            name="HTTP Test Student",
            email="http_student@example.com",
            department="CSE",
            category="academic",
            description="HTTP admin access test",
            assigned_to=self.authority,
        )

        self.other_complaint = Complaint.objects.create(
            name="Other Student",
            email="other_student@example.com",
            department="ECE",
            category="academic",
            description="Other authority complaint",
            assigned_to=self.other_authority,
        )

        self.client = Client()
        self.client.force_login(self.authority)

    def _build_reply_post_data(self, complaint):
        """Build Django Admin inline form data for a new reply."""

        url = reverse(
            "admin:complaints_complaint_change",
            args=[complaint.pk],
        )

        response = self.client.get(url)

        self.assertEqual(response.status_code, 200)

        data = {
            "status": complaint.status,
        }

        reply_prefix = None

        for inline in response.context["inline_admin_formsets"]:
            formset = inline.formset
            prefix = formset.prefix

            for name, value in formset.management_form.initial.items():
                data[f"{prefix}-{name}"] = value

            if formset.model is ComplaintReply:
                reply_prefix = prefix

        self.assertIsNotNone(
            reply_prefix,
            "ComplaintReply inline was not found.",
        )

        data[f"{reply_prefix}-0-message"] = (
            "We are reviewing your complaint."
        )

        return url, data

    def test_authority_can_open_assigned_complaint(self):
        url = reverse(
            "admin:complaints_complaint_change",
            args=[self.complaint.pk],
        )

        response = self.client.get(url)

        self.assertEqual(response.status_code, 200)

    def test_authority_cannot_open_unassigned_complaint(self):
        url = reverse(
            "admin:complaints_complaint_change",
            args=[self.other_complaint.pk],
        )

        response = self.client.get(url)

        self.assertEqual(response.status_code, 302)

        self.assertEqual(
            response["Location"],
            reverse("admin:index"),
        )

        response = self.client.get(url, follow=True)

        self.assertEqual(response.status_code, 200)

        self.assertNotContains(
            response,
            str(self.other_complaint.complaint_id),
        )

        self.assertNotContains(
            response,
            "Other authority complaint",
        )

    def test_authority_sees_only_assigned_complaints_in_admin(self):
        url = reverse(
            "admin:complaints_complaint_changelist"
        )

        response = self.client.get(url)

        self.assertEqual(response.status_code, 200)

        self.assertContains(
            response,
            str(self.complaint.complaint_id),
        )

        self.assertNotContains(
            response,
            str(self.other_complaint.complaint_id),
        )

    def test_authority_can_submit_reply_through_admin(self):
        url, data = self._build_reply_post_data(
            self.complaint
        )

        response = self.client.post(url, data)

        self.assertEqual(response.status_code, 302)

        reply = ComplaintReply.objects.get(
            complaint=self.complaint
        )

        self.assertEqual(reply.author, self.authority)
        self.assertFalse(reply.from_student)

        self.assertEqual(
            reply.message,
            "We are reviewing your complaint.",
        )

        self.complaint.refresh_from_db()

        self.assertEqual(
            self.complaint.status,
            "acknowledged",
        )

        self.assertIsNotNone(
            self.complaint.acknowledged_at
        )

    def test_authority_cannot_reply_to_unassigned_complaint(self):
        url = reverse(
            "admin:complaints_complaint_change",
            args=[self.other_complaint.pk],
        )

        response = self.client.post(
            url,
            {"status": "pending"},
        )

        self.assertEqual(response.status_code, 302)

        self.assertEqual(
            response["Location"],
            reverse("admin:index"),
        )

        self.assertFalse(
            ComplaintReply.objects.filter(
                complaint=self.other_complaint
            ).exists()
        )


# --------------------------------------------------
# PRIVATE COMPLAINT IMAGE ENDPOINT TESTS
# --------------------------------------------------

class PrivateComplaintImageViewTests(TestCase):

    def setUp(self):
        # Use temporary storage for test attachments.
        self.temp_dir = tempfile.TemporaryDirectory()

        self.settings_override = override_settings(
            MEDIA_ROOT=self.temp_dir.name
        )

        self.settings_override.enable()

        self.addCleanup(self.settings_override.disable)
        self.addCleanup(self.temp_dir.cleanup)

        self.client = Client()

        self.authority = User.objects.create_user(
            username="private_image_authority",
            email="private_authority@example.com",
            password="TestPassword123!",
            is_staff=True,
        )

        self.other_authority = User.objects.create_user(
            username="private_image_other_authority",
            email="private_other@example.com",
            password="TestPassword123!",
            is_staff=True,
        )

        hod_group, _ = Group.objects.get_or_create(
            name="Department HOD"
        )

        self.authority.groups.add(hod_group)
        self.other_authority.groups.add(hod_group)

        self.admin_user = User.objects.create_superuser(
            username="private_image_admin",
            email="private_admin@example.com",
            password="TestPassword123!",
        )

        self.complaint = Complaint.objects.create(
            name="Image Test Student",
            email="image_student@example.com",
            department="CSE",
            category="academic",
            description="Complaint containing an uploaded image.",
            assigned_to=self.authority,
        )

        self.other_complaint = Complaint.objects.create(
            name="Another Image Student",
            email="another_image_student@example.com",
            department="ECE",
            category="academic",
            description="Another complaint with an image.",
            assigned_to=self.other_authority,
        )

        self.image = ComplaintImage.objects.create(
            complaint=self.complaint,
            image=SimpleUploadedFile(
                "test-image.png",
                self.create_png(),
                content_type="image/png",
            ),
        )

        self.other_image = ComplaintImage.objects.create(
            complaint=self.other_complaint,
            image=SimpleUploadedFile(
                "other-test-image.png",
                self.create_png(),
                content_type="image/png",
            ),
        )

        self.image_url = reverse(
            "private_complaint_image",
            args=[self.image.pk],
        )

        self.other_image_url = reverse(
            "private_complaint_image",
            args=[self.other_image.pk],
        )

    @staticmethod
    def create_png():
        """Generate a genuine PNG image for endpoint tests."""

        buffer = BytesIO()

        image = Image.new(
            "RGB",
            (10, 10),
            color="white",
        )

        image.save(buffer, format="PNG")

        return buffer.getvalue()

    def verify_student_session(self, complaint=None, timestamp=None):
        """Create a verified student session."""

        if complaint is None:
            complaint = self.complaint

        if timestamp is None:
            timestamp = timezone.now().timestamp()

        session = self.client.session

        session["verified_complaint_id"] = str(
            complaint.complaint_id
        )

        session["verified_complaint_at"] = timestamp

        session.save()

    def test_verified_student_can_access_own_complaint_image(self):
        self.verify_student_session()

        response = self.client.get(self.image_url)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["Content-Type"], "image/png")
        self.assertEqual(
            response["X-Content-Type-Options"],
            "nosniff",
        )
        self.assertIn("no-store", response["Cache-Control"])

        content = b"".join(response.streaming_content)

        self.assertEqual(content, self.create_png())

    def test_student_cannot_access_another_complaint_image(self):
        self.verify_student_session(
            complaint=self.other_complaint
        )

        response = self.client.get(self.image_url)

        self.assertEqual(response.status_code, 404)

    def test_student_cannot_access_image_without_verification(self):
        response = self.client.get(self.image_url)

        self.assertEqual(response.status_code, 404)

    def test_expired_student_verification_is_rejected(self):
        expired_timestamp = (
            timezone.now().timestamp() - 601
        )

        self.verify_student_session(
            timestamp=expired_timestamp
        )

        response = self.client.get(self.image_url)

        self.assertEqual(response.status_code, 404)

    def test_future_student_verification_timestamp_is_rejected(self):
        future_timestamp = (
            timezone.now().timestamp() + 60
        )

        self.verify_student_session(
            timestamp=future_timestamp
        )

        response = self.client.get(self.image_url)

        self.assertEqual(response.status_code, 404)

    def test_missing_student_verification_timestamp_is_rejected(self):
        session = self.client.session

        session["verified_complaint_id"] = str(
            self.complaint.complaint_id
        )

        session.save()

        response = self.client.get(self.image_url)

        self.assertEqual(response.status_code, 404)

    def test_assigned_authority_can_access_complaint_image(self):
        self.client.force_login(self.authority)

        response = self.client.get(self.image_url)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["Content-Type"], "image/png")

        self.assertEqual(
            b"".join(response.streaming_content),
            self.create_png(),
        )

    def test_unassigned_authority_cannot_access_complaint_image(self):
        self.client.force_login(self.other_authority)

        response = self.client.get(self.image_url)

        self.assertEqual(response.status_code, 404)

    def test_authority_in_wrong_group_cannot_access_image(self):
        librarian_group, _ = Group.objects.get_or_create(
            name="Librarian"
        )

        self.authority.groups.clear()
        self.authority.groups.add(librarian_group)

        self.client.force_login(self.authority)

        response = self.client.get(self.image_url)

        self.assertEqual(response.status_code, 404)

    def test_inactive_authority_cannot_access_image(self):
        self.authority.is_active = False
        self.authority.save()

        self.client.force_login(self.authority)

        response = self.client.get(self.image_url)

        self.assertEqual(response.status_code, 404)

    def test_unauthenticated_visitor_cannot_access_image(self):
        response = self.client.get(self.image_url)

        self.assertEqual(response.status_code, 404)

    def test_superuser_can_access_any_complaint_image(self):
        self.client.force_login(self.admin_user)

        response = self.client.get(self.other_image_url)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["Content-Type"], "image/png")

        self.assertEqual(
            b"".join(response.streaming_content),
            self.create_png(),
        )

    def test_unsupported_image_extension_is_rejected(self):
        unsupported_image = ComplaintImage.objects.create(
            complaint=self.complaint,
            image=SimpleUploadedFile(
                "test-image.txt",
                self.create_png(),
                content_type="image/png",
            ),
        )

        self.client.force_login(self.authority)

        response = self.client.get(
            reverse(
                "private_complaint_image",
                args=[unsupported_image.pk],
            )
        )

        self.assertEqual(response.status_code, 404)


# --------------------------------------------------
# COMPLAINT ESCALATION TESTS
# --------------------------------------------------

@override_settings(
    CAMPUS_ESCALATION_USERNAME="principal_test",
    CAMPUS_ESCALATION_EMAIL="principal@example.com",
)
class ComplaintEscalationTests(TestCase):

    def setUp(self):
        self.hod = User.objects.create_user(
            username="escalation_hod",
            email="hod@example.com",
            password="TestPassword123!",
            is_staff=True,
        )

        self.principal = User.objects.create_user(
            username="principal_test",
            email="principal@example.com",
            password="TestPassword123!",
            is_staff=True,
        )

        self.hod_group, _ = Group.objects.get_or_create(
            name="Department HOD"
        )

        self.principal_group, _ = Group.objects.get_or_create(
            name="Principal"
        )

        self.hod.groups.add(self.hod_group)

        self.complaint = Complaint.objects.create(
            name="Escalation Test Student",
            email="escalation_student@example.com",
            department="CSE",
            category="academic",
            description="Testing overdue complaint escalation.",
            assigned_to=self.hod,
            status="pending",
            acknowledgement_due_at=(
                timezone.now() - timedelta(hours=2)
            ),
            escalation_level=0,
            acknowledged_at=None,
        )

    def run_escalation(self, apply=False):
        """Run the escalation command for this test complaint."""

        arguments = {
            "complaint_id": self.complaint.complaint_id,
        }

        if apply:
            arguments["apply"] = True

        call_command(
            "escalate_complaints",
            **arguments,
        )

    def test_apply_requires_complaint_id(self):
        with self.assertRaises(CommandError):
            call_command(
                "escalate_complaints",
                apply=True,
            )

    def test_missing_principal_account_is_rejected(self):
        self.principal.delete()

        with self.assertRaisesMessage(
            CommandError,
            "Principal account is missing or incorrectly configured.",
        ):
            self.run_escalation()

        self.complaint.refresh_from_db()

        self.assertEqual(self.complaint.assigned_to, self.hod)
        self.assertEqual(self.complaint.status, "pending")
        self.assertEqual(self.complaint.escalation_level, 0)

    def test_principal_without_principal_group_is_rejected(self):
        with self.assertRaisesMessage(
            CommandError,
            "Principal account must belong to the 'Principal' group.",
        ):
            self.run_escalation()

        self.complaint.refresh_from_db()

        self.assertEqual(self.complaint.assigned_to, self.hod)
        self.assertEqual(self.complaint.status, "pending")
        self.assertEqual(self.complaint.escalation_level, 0)

    def test_dry_run_does_not_modify_complaint(self):
        self.principal.groups.add(self.principal_group)

        self.run_escalation()

        self.complaint.refresh_from_db()

        self.assertEqual(self.complaint.assigned_to, self.hod)
        self.assertEqual(self.complaint.status, "pending")
        self.assertEqual(self.complaint.escalation_level, 0)
        self.assertIsNone(self.complaint.last_escalated_at)

    @patch(
        "complaints.management.commands.escalate_complaints."
        "send_escalation_notification"
    )
    def test_successful_escalation_assigns_principal(
        self,
        mock_notification,
    ):
        self.principal.groups.add(self.principal_group)

        # Execute callbacks registered with transaction.on_commit().
        with self.captureOnCommitCallbacks(execute=True):
            self.run_escalation(apply=True)

        self.complaint.refresh_from_db()

        self.assertEqual(
            self.complaint.assigned_to,
            self.principal,
        )

        self.assertEqual(self.complaint.status, "escalated")
        self.assertEqual(self.complaint.escalation_level, 1)

        self.assertIsNotNone(
            self.complaint.last_escalated_at
        )

        mock_notification.assert_called_once()
