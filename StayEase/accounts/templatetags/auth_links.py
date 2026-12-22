from urllib.parse import urlencode

from django import template
from django.urls import reverse

register = template.Library()


@register.simple_tag(takes_context=True)
def auth_link(context, route):
    request = context["request"]
    params = {}
    if request.GET.get("next"):
        params["next"] = request.GET["next"]
    if request.POST.get("role", request.GET.get("role")) == "owner":
        params["role"] = "owner"
    return reverse(route) + ("?" + urlencode(params, safe="/") if params else "")
