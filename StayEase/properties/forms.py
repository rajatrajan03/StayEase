from django import forms
from .models import Property, Room

class PropertyForm(forms.ModelForm):
    class Meta:
        model = Property
        fields = [
            "name",
            "description",
            "address",
            "city",
            "state",
            "pincode",
            "landmark",
            "main_image",
            "back_image",
        ]

        widgets = {
            "name": forms.TextInput(attrs={}),
            "description": forms.Textarea(attrs={"rows": 4}),
            "address": forms.TextInput(attrs={}),
            "city": forms.TextInput(attrs={}),
            "state": forms.TextInput(attrs={}),
            "pincode": forms.TextInput(attrs={}),
            "landmark": forms.TextInput(attrs={}),
            "main_image": forms.FileInput(attrs={"accept": "image/*"}),
            "back_image": forms.FileInput(attrs={"accept": "image/*"}),
        }


class RoomForm(forms.ModelForm):
    amenity_choices = forms.MultipleChoiceField(
        required=False, widget=forms.CheckboxSelectMultiple,
        choices=[(a, a) for a in Room.AMENITIES],
    )

    class Meta:
        model = Room
        fields = ["room_number", "room_type", "gender", "rent", "capacity", "food_included", "description", "image", "is_available"]
        widgets = {
            "room_number": forms.TextInput(attrs={"placeholder": "e.g. 101"}),
            "rent": forms.NumberInput(attrs={"min": "1", "step": "any", "placeholder": "6500"}),
            "capacity": forms.NumberInput(attrs={"min": "1", "placeholder": "2"}),
            "description": forms.Textarea(attrs={"rows": 3, "placeholder": "What is nice about this room?"}),
            "image": forms.FileInput(attrs={"accept": "image/*"}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if self.instance.pk:
            self.initial.setdefault("amenity_choices", self.instance.amenity_list)

    def clean_rent(self):
        rent = self.cleaned_data["rent"]
        if rent <= 0:
            raise forms.ValidationError("Rent must be more than 0.")
        return rent

    def clean_capacity(self):
        capacity = self.cleaned_data["capacity"]
        if capacity < 1:
            raise forms.ValidationError("Capacity must be at least 1.")
        return capacity

    def save(self, commit=True):
        room = super().save(commit=False)
        room.amenities = ",".join(self.cleaned_data.get("amenity_choices") or [])
        if commit:
            room.save()
        return room
