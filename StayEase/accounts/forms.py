import re
from datetime import date

from django import forms

from .crypto import encrypt
from .models import Identity, PayoutDetails

_D = [[0,1,2,3,4,5,6,7,8,9],[1,2,3,4,0,6,7,8,9,5],[2,3,4,0,1,7,8,9,5,6],[3,4,0,1,2,8,9,5,6,7],[4,0,1,2,3,9,5,6,7,8],
      [5,9,8,7,6,0,4,3,2,1],[6,5,9,8,7,1,0,4,3,2],[7,6,5,9,8,2,1,0,4,3],[8,7,6,5,9,3,2,1,0,4],[9,8,7,6,5,4,3,2,1,0]]
_P = [[0,1,2,3,4,5,6,7,8,9],[1,5,7,6,2,8,3,0,9,4],[5,8,0,3,7,9,6,1,4,2],[8,9,1,6,0,4,3,5,2,7],
      [9,4,5,3,1,2,6,8,7,0],[4,2,8,6,5,7,3,9,0,1],[2,7,9,3,8,0,6,4,1,5],[7,0,4,6,9,1,3,2,5,8]]


def valid_aadhaar(n):
    if not re.fullmatch(r"[2-9]\d{11}", n):
        return False
    c = 0
    for i, ch in enumerate(reversed(n)):
        c = _D[c][_P[i % 8][int(ch)]]
    return c == 0


RULES = {
    "aadhaar": (valid_aadhaar, "That is not a valid 12 digit Aadhaar number."),
    "pan": (lambda n: re.fullmatch(r"[A-Z]{5}\d{4}[A-Z]", n), "PAN looks like ABCDE1234F."),
    "passport": (lambda n: re.fullmatch(r"[A-Z]\d{7}", n), "Passport number looks like K1234567."),
    "voter": (lambda n: re.fullmatch(r"[A-Z]{3}\d{7}", n), "Voter ID looks like ABC1234567."),
    "license": (lambda n: re.fullmatch(r"[A-Z]{2}\d{11,14}", n), "Licence number looks like UP3020210012345."),
}


class IdentityForm(forms.ModelForm):
    id_number = forms.CharField(max_length=24, widget=forms.TextInput(attrs={"autocomplete": "off", "placeholder": "Enter the number on your ID"}))
    consent = forms.BooleanField(error_messages={"required": "Please confirm so we can save your ID."})

    class Meta:
        model = Identity
        fields = ["date_of_birth", "address", "city", "state", "pincode", "id_type"]
        widgets = {
            "date_of_birth": forms.DateInput(attrs={"type": "date"}),
            "address": forms.Textarea(attrs={"rows": 3, "placeholder": "House, street, area"}),
            "pincode": forms.TextInput(attrs={"inputmode": "numeric", "maxlength": 6}),
        }

    def clean_date_of_birth(self):
        d, t = self.cleaned_data["date_of_birth"], date.today()
        age = t.year - d.year - ((t.month, t.day) < (d.month, d.day))
        if age < 16 or age > 110:
            raise forms.ValidationError("Please check your date of birth. You need to be at least 16.")
        return d

    def clean_pincode(self):
        p = self.cleaned_data["pincode"]
        if not re.fullmatch(r"[1-9]\d{5}", p):
            raise forms.ValidationError("Enter a 6 digit pincode.")
        return p

    def clean(self):
        data = super().clean()
        kind, raw = data.get("id_type"), data.get("id_number")
        if kind and raw:
            n = re.sub(r"[\s-]", "", raw).upper()
            check, msg = RULES[kind]
            if not check(n):
                self.add_error("id_number", msg)
            data["id_number"] = n
        return data

    def save(self, commit=True):
        obj = super().save(commit=False)
        n = self.cleaned_data["id_number"]
        obj.id_number_encrypted = encrypt(n)
        obj.id_last4 = n[-4:]
        if commit:
            obj.save()
        return obj


class PayoutForm(forms.ModelForm):
    class Meta:
        model = PayoutDetails
        fields = ["account_name", "upi_id"]
        labels = {"upi_id": "UPI ID", "account_name": "Name on the account"}
        widgets = {"upi_id": forms.TextInput(attrs={"placeholder": "name@okaxis"})}

    def clean_upi_id(self):
        v = self.cleaned_data["upi_id"].strip()
        if not re.fullmatch(r"[\w.\-]{2,}@[a-zA-Z][\w.\-]+", v):
            raise forms.ValidationError("A UPI ID looks like name@okaxis.")
        return v
