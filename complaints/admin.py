from django.contrib import admin
from django.utils import timezone

from .models import (
    Complaint,
    ComplaintImage,
    ComplaintReply,
)


class ComplaintImageInline(admin.TabularInline):
    model = ComplaintImage
    extra = 0
    readonly_fields = ["uploaded_at"]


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
        # Existing replies (including student messages) are
        # read-only. New replies can still be added.
        return False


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

    def save_model(self, request, obj, form, change):

        # The assigned authority moving a complaint out of
        # "pending" counts as acknowledging it.
        if (
            change
            and "status" in form.changed_data
            and obj.status in ("acknowledged", "in_progress", "resolved")
            and obj.acknowledged_at is None
            and obj.assigned_to_id == request.user.pk
        ):
            obj.acknowledged_at = timezone.now()

        super().save_model(request, obj, form, change)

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

            # A reply from the assigned authority acknowledges
            # the complaint.
            if authority_replied:
                Complaint.objects.filter(
                    pk=complaint.pk,
                    acknowledged_at__isnull=True,
                ).update(acknowledged_at=timezone.now())

                Complaint.objects.filter(
                    pk=complaint.pk,
                    status="pending",
                ).update(status="acknowledged")

        else:
            super().save_formset(
                request,
                form,
                formset,
                change,
            )

    def get_queryset(self, request):
        queryset = super().get_queryset(request)

        if request.user.is_superuser:
            return queryset

        return queryset.filter(
            assigned_to=request.user
        )

    def has_view_permission(self, request, obj=None):
        allowed = super().has_view_permission(request, obj)

        if not allowed:
            return False

        if request.user.is_superuser or obj is None:
            return True

        return obj.assigned_to_id == request.user.pk

    def has_change_permission(self, request, obj=None):
        allowed = super().has_change_permission(request, obj)

        if not allowed:
            return False

        if request.user.is_superuser or obj is None:
            return True

        return obj.assigned_to_id == request.user.pk

    def has_add_permission(self, request):
        return (
            request.user.is_superuser
            and super().has_add_permission(request)
        )

    def has_delete_permission(self, request, obj=None):
        return (
            request.user.is_superuser
            and super().has_delete_permission(request, obj)
        )

    def get_readonly_fields(self, request, obj=None):
        fields = list(
            super().get_readonly_fields(request, obj)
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

        return list(set(fields + protected_fields))


@admin.register(ComplaintImage)
class ComplaintImageAdmin(admin.ModelAdmin):

    list_display = [
        "id",
        "complaint",
        "uploaded_at",
    ]

    readonly_fields = ["uploaded_at"]