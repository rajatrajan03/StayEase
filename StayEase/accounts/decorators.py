from functools import wraps

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import redirect

from .models import UserProfile


def owner_required(view):
    @login_required(login_url="login")
    @wraps(view)
    def wrapper(request, *args, **kwargs):
        profile, _ = UserProfile.objects.get_or_create(user=request.user)
        if profile.role != "owner":
            messages.error(request, "That page is only for property owners.")
            return redirect("dashboard")
        return view(request, *args, **kwargs)
    return wrapper
