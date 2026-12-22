import re

from django.core.exceptions import ValidationError

MOBILE_PATTERN = r"(?:\+91 ?)?([6-9][0-9]{4}) ?([0-9]{5})"
MOBILE_HINT = "Enter a 10-digit Indian mobile number starting with 6–9, optionally prefixed by +91."


def clean_mobile(value, *, required=True):
    if not value and not required:
        return ""
    match = re.fullmatch(MOBILE_PATTERN, value or "")
    if not match:
        raise ValidationError(MOBILE_HINT)
    return "".join(match.groups())
