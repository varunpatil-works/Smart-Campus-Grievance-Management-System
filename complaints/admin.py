
from django.contrib import admin
from django.urls import reverse
from django.utils import timezone
from django.utils.html import format_html

from .models import (
    Complaint,
    ComplaintImage,
    ComplaintReply,
)

from .routing import (
    AUTHORITY_GROUPS,
    user_can_access_complaint,
)


# --------------------------------------------------
# COMPLAINT IMAGE INLINE
# --------------------------------------------------

class ComplaintImageInline(admin.TabularInline):

    model = ComplaintImage
    extra = 0
    can_delete = False

    fields = [
        "private_image_link",
        "uploaded_at",
    ]

    readonly_fields = [
        "private_image_link",
        "uploaded_at",
    ]

    def has_add_permission(self, request, obj=None):
        return False

    @admin.display(description="Uploaded image")
    def private_image_link(self, obj):

        if not obj or not obj.pk:
            return "No image"

        image_url = reverse(
            "private_complaint_image",
            args=[obj.pk],
        )

        return format_html(
            '<a href="{}" target="_blank" rel="noopener noreferrer">'
            'View protected image</a>',
            image_url,
        )


# --------------------------------------------------
# COMPLAINT REPLY INLINE
# --------------------------------------------------

class ComplaintReplyInline(admin.StackedInline):

    model = ComplaintReply
    extra = 1

    fields = [
        "message",
        "author",
        "from_student",
        "created_at",
    ]

    readonly_fields = [
        "author",
        "from_student",
        "created_at",
    ]

    can_delete = False

    def has_change_permission(self, request, obj=None):
        return False


# --------------------------------------------------
# COMPLAINT ADMIN
# --------------------------------------------------

@admin.register(Complaint)
class ComplaintAdmin(admin.ModelAdmin):

    list_display = [
        "complaint_id",
        "name",
        "department",
        "category",
        "status",
        "assigned_to",
        "acknowledgement_due_at",
        "acknowledged_at",
        "escalation_level",
        "created_at",
    ]

    list_filter = [
        "status",
        "department",
        "category",
        "assigned_to",
        "created_at",
    ]

    search_fields = [
        "complaint_id",
        "name",
        "email",
        "description",
    ]

    readonly_fields = [
        "complaint_id",
        "created_at",
        "updated_at",
    ]

    inlines = [
        ComplaintImageInline,
        ComplaintReplyInline,
    ]

    ordering = ["-created_at"]
    list_per_page = 20

    # --------------------------------------------------
    # AUTHORITY GROUP VALIDATION
    # --------------------------------------------------

    def _is_authority_user(self, user):

        allowed_groups = [
            *AUTHORITY_GROUPS.values(),
            "Principal",
        ]

        return (
            user.is_authenticated
            and user.is_active
            and user.is_staff
            and not user.is_superuser
            and user.groups.filter(
                name__in=allowed_groups
            ).exists()
        )

    # --------------------------------------------------
    # SAVE COMPLAINT
    # --------------------------------------------------

    def save_model(self, request, obj, form, change):

        if (
            change
            and "status" in form.changed_data
            and obj.status in (
                "acknowledged",
                "in_progress",
                "resolved",
            )
            and obj.acknowledged_at is None
            and obj.assigned_to_id == request.user.pk
        ):
            obj.acknowledged_at = timezone.now()

        super().save_model(
            request,
            obj,
            form,
            change,
        )

    # --------------------------------------------------
    # SAVE COMPLAINT REPLIES
    # --------------------------------------------------

    def save_formset(self, request, form, formset, change):

        if formset.model is ComplaintReply:

            instances = formset.save(commit=False)
            complaint = form.instance
            authority_replied = False

            for instance in instances:

                if instance.pk is None:

                    instance.author = request.user
                    instance.from_student = False

                    if complaint.assigned_to_id == request.user.pk:
                        authority_replied = True

                instance.save()

            formset.save_m2m()

            if authority_replied:

                Complaint.objects.filter(
                    pk=complaint.pk,
                    acknowledged_at__isnull=True,
                ).update(
                    acknowledged_at=timezone.now()
                )

                Complaint.objects.filter(
                    pk=complaint.pk,
                    status="pending",
                ).update(
                    status="acknowledged"
                )

        else:

            super().save_formset(
                request,
                form,
                formset,
                change,
            )

    # --------------------------------------------------
    # QUERYSET RESTRICTIONS
    # --------------------------------------------------

    def get_queryset(self, request):

        queryset = super().get_queryset(request)

        if request.user.is_superuser:
            return queryset

        if not self._is_authority_user(request.user):
            return queryset.none()

        return queryset.filter(
            assigned_to=request.user
        ).select_related(
            "assigned_to"
        ).prefetch_related(
            "assigned_to__groups"
        )

    # --------------------------------------------------
    # VIEW PERMISSION
    # --------------------------------------------------

    def has_view_permission(self, request, obj=None):

        allowed = super().has_view_permission(
            request,
            obj,
        )

        if not allowed:
            return False

        if request.user.is_superuser:
            return True

        if obj is None:
            return self._is_authority_user(request.user)

        return user_can_access_complaint(
            request.user,
            obj,
        )

    # --------------------------------------------------
    # CHANGE PERMISSION
    # --------------------------------------------------

    def has_change_permission(self, request, obj=None):

        allowed = super().has_change_permission(
            request,
            obj,
        )

        if not allowed:
            return False

        if request.user.is_superuser:
            return True

        if obj is None:
            return self._is_authority_user(request.user)

        return user_can_access_complaint(
            request.user,
            obj,
        )

    # --------------------------------------------------
    # ADD PERMISSION
    # --------------------------------------------------

    def has_add_permission(self, request):

        return (
            request.user.is_superuser
            and super().has_add_permission(request)
        )

    # --------------------------------------------------
    # DELETE PERMISSION
    # --------------------------------------------------

    def has_delete_permission(self, request, obj=None):

        return (
            request.user.is_superuser
            and super().has_delete_permission(
                request,
                obj,
            )
        )

    # --------------------------------------------------
    # READ-ONLY FIELDS
    # --------------------------------------------------

    def get_readonly_fields(self, request, obj=None):

        fields = list(
            super().get_readonly_fields(
                request,
                obj,
            )
        )

        if request.user.is_superuser:
            return fields

        protected_fields = [
            "complaint_id",
            "name",
            "email",
            "department",
            "category",
            "description",
            "assigned_to",
            "created_at",
            "updated_at",
            "acknowledgement_due_at",
            "escalation_level",
            "last_escalated_at",
            "acknowledged_at",
        ]

        return list(
            set(fields + protected_fields)
        )


# --------------------------------------------------
# STANDALONE COMPLAINT IMAGE ADMIN
# --------------------------------------------------

@admin.register(ComplaintImage)
class ComplaintImageAdmin(admin.ModelAdmin):

    list_display = [
        "id",
        "complaint",
        "uploaded_at",
    ]

    fields = [
        "complaint",
        "private_image_link",
        "uploaded_at",
    ]

    readonly_fields = [
        "private_image_link",
        "uploaded_at",
    ]

    @admin.display(description="Uploaded image")
    def private_image_link(self, obj):

        if not obj or not obj.pk:
            return "No image"

        image_url = reverse(
            "private_complaint_image",
            args=[obj.pk],
        )

        return format_html(
            '<a href="{}" target="_blank" rel="noopener noreferrer">'
            'View protected image</a>',
            image_url,
        )

    def has_module_permission(self, request):
        return request.user.is_superuser

    def get_queryset(self, request):

        queryset = super().get_queryset(request)

        if not request.user.is_superuser:
            return queryset.none()

        return queryset

    def has_view_permission(self, request, obj=None):
        return request.user.is_superuser

    def has_add_permission(self, request):
        return request.user.is_superuser

    def has_change_permission(self, request, obj=None):
        return request.user.is_superuser

    def has_delete_permission(self, request, obj=None):
        return request.user.is_superuser
