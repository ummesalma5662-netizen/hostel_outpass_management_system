"""Shared route helpers and role-based access decorators."""

from functools import wraps
from flask import flash, redirect, session, url_for


def login_required(*allowed_roles):
    """Ensure the session holds an authenticated user with one of `allowed_roles`."""

    def decorator(view_func):
        @wraps(view_func)
        def wrapped(*args, **kwargs):
            role = session.get("role")
            user_id = session.get("user_id")
            if not user_id or not role:
                flash("Please sign in to continue.", "warning")
                return redirect(url_for("auth.index"))
            if allowed_roles and role not in allowed_roles:
                flash("You are not authorized to access that page.", "danger")
                return redirect(url_for("auth.redirect_dashboard"))
            return view_func(*args, **kwargs)

        return wrapped

    return decorator
