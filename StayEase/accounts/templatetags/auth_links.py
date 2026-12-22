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


@register.simple_tag(takes_context=True)
def browsing_return(context):
    """Expose only public browsing pages as back links on the auth forms."""
    from urllib.parse import urlsplit
    from django.urls import Resolver404, resolve
    from properties.models import Room

    destination = context["request"].GET.get("next", "")
    if not destination.startswith("/") or destination.startswith("//") or "\\" in destination:
        return ""
    try:
        parts = urlsplit(destination)
        match = resolve(parts.path)
    except (ValueError, Resolver404):
        return ""
    if match.url_name in ("tenant_property_list", "tenant_property_detail"):
        return destination
    if match.url_name == "room_detail":
        prop = Room.objects.filter(pk=match.kwargs["pk"], property__is_active=True,
                                   property__is_paid_listing=True).values_list("property_id", flat=True).first()
        if prop:
            return reverse("tenant_property_detail", args=[prop]) + ("?" + parts.query if parts.query else "")
    return ""
