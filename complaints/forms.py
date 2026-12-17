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