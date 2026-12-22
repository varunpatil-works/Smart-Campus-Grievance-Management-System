
from django import forms

from .models import Complaint


class ComplaintForm(forms.ModelForm):

    class Meta:
        model = Complaint

        fields = [
            "name",
            "email",
            "department",
            "category",
            "description",
        ]

        widgets = {
            "name": forms.TextInput(attrs={
                "placeholder": "Enter your full name"
            }),
            "email": forms.EmailInput(attrs={
                "placeholder": "Enter your email address"
            }),
            "description": forms.Textarea(attrs={
                "placeholder": "Explain your complaint clearly...",
                "rows": 5
            }),
        }


class ComplaintTrackingForm(forms.Form):

    complaint_id = forms.UUIDField(
        label="Complaint ID",
        widget=forms.TextInput(
            attrs={
                "placeholder": "Enter your complaint ID",
                "class": "form-control",
            }
        ),
    )

    email = forms.EmailField(
        label="Registered Email Address",
        widget=forms.EmailInput(
            attrs={
                "placeholder": "Enter your registered email",
                "class": "form-control",
            }
        ),
    )


class ComplaintOTPForm(forms.Form):

    code = forms.CharField(
        label="Verification Code",
        min_length=6,
        max_length=6,
        widget=forms.TextInput(
            attrs={
                "placeholder": "Enter six-digit code",
                "class": "form-control",
                "inputmode": "numeric",
                "autocomplete": "one-time-code",
                "maxlength": "6",
                "minlength": "6",
                "pattern": "[0-9]{6}",
            }
        ),
    )

    def clean_code(self):
        code = self.cleaned_data["code"]

        if not code.isdigit():
            raise forms.ValidationError(
                "Enter a valid six-digit verification code."
            )

        return code


class StudentFollowUpForm(forms.Form):

    message = forms.CharField(
        label="Your message",
        min_length=5,
        max_length=2000,
        widget=forms.Textarea(
            attrs={
                "rows": 4,
            }
        ),
    )
