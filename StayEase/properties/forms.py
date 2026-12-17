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


class BulkRoomForm(forms.Form):
    first_floor = forms.IntegerField(min_value=0, max_value=60, initial=1)
    floors = forms.IntegerField(min_value=1, max_value=30, initial=3)
    rooms_per_floor = forms.IntegerField(min_value=1, max_value=60, initial=8)
    rent = forms.DecimalField(min_value=1, max_digits=10, decimal_places=2, initial=7000)
    capacity = forms.IntegerField(min_value=1, max_value=20, initial=2)
    room_type = forms.ChoiceField(choices=Room.ROOM_TYPES)
    gender = forms.ChoiceField(choices=Room.GENDERS)
    food_included = forms.BooleanField(required=False)
    amenity_choices = forms.MultipleChoiceField(required=False, widget=forms.CheckboxSelectMultiple, choices=[(a, a) for a in Room.AMENITIES])

    def clean(self):
        data = super().clean()
        if (data.get("floors") or 0) * (data.get("rooms_per_floor") or 0) > 300:
            raise forms.ValidationError("That is more than 300 rooms in one go. Add them in smaller batches.")
        return data
