import re
from datetime import date, timedelta

from django import forms

from .models import Booking, BookingDetail, ServiceRequest


def clean_phone_number(value):
    digits = re.sub(r"\D", "", value or "")
    if not 10 <= len(digits) <= 13:
        raise forms.ValidationError("Enter a valid phone number, at least 10 digits.")
    return value.strip()


class RequestForm(forms.ModelForm):
    move_in_date = forms.DateField(widget=forms.DateInput(attrs={"type": "date"}))

    class Meta:
        model = BookingDetail
        fields = ["stay_months", "occupation", "organisation", "phone", "emergency_name", "emergency_phone", "message"]
        widgets = {
            "stay_months": forms.NumberInput(attrs={"min": 1, "max": 36}),
            "organisation": forms.TextInput(attrs={"placeholder": "e.g. Lovely Professional University"}),
            "phone": forms.TextInput(attrs={"type": "tel", "placeholder": "98765 43210"}),
            "emergency_name": forms.TextInput(attrs={"placeholder": "Parent or guardian"}),
            "emergency_phone": forms.TextInput(attrs={"type": "tel", "placeholder": "98765 43210"}),
            "message": forms.Textarea(attrs={"rows": 3, "placeholder": "Anything the owner should know (optional)"}),
        }

    def clean_move_in_date(self):
        d = self.cleaned_data["move_in_date"]
        if not date.today() <= d <= date.today() + timedelta(days=365):
            raise forms.ValidationError("Pick a date between today and one year from now.")
        return d

    def clean_stay_months(self):
        m = self.cleaned_data["stay_months"]
        if not 1 <= m <= 36:
            raise forms.ValidationError("Stay can be 1 to 36 months.")
        return m

    def clean_phone(self):
        return clean_phone_number(self.cleaned_data.get("phone"))

    def clean_emergency_phone(self):
        return clean_phone_number(self.cleaned_data.get("emergency_phone"))


class MoveInForm(forms.ModelForm):
    class Meta:
        model = BookingDetail
        fields = ["permanent_address", "id_type", "food_pref", "arrival_time"]
        widgets = {
            "permanent_address": forms.Textarea(attrs={"rows": 3, "placeholder": "House, street, city, state, pincode"}),
            "arrival_time": forms.TimeInput(attrs={"type": "time"}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for f in self.fields.values():
            f.required = True


class ServiceRequestForm(forms.ModelForm):
    class Meta:
        model = ServiceRequest
        fields = ["booking", "category", "priority", "description"]
        labels = {"booking": "Which room?"}
        widgets = {"description": forms.Textarea(attrs={"rows": 4, "placeholder": "e.g. The geyser has not heated water since yesterday"})}

    def __init__(self, user, *args, **kwargs):
        super().__init__(*args, **kwargs)
        qs = Booking.objects.filter(tenant=user, status="confirmed").select_related("room__property")
        self.fields["booking"].queryset = qs
        self.fields["booking"].empty_label = None
        self.fields["booking"].label_from_instance = lambda b: f"{b.room.property.name}, Room {b.room.room_number}"
