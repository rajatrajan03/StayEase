from django import template

from accounts.phone import MOBILE_HINT, MOBILE_PATTERN

register = template.Library()


@register.inclusion_tag("accounts/_mobile.html")
def mobile_input(value, required=False):
    return {"value": value, "required": required, "pattern": MOBILE_PATTERN, "hint": MOBILE_HINT}
