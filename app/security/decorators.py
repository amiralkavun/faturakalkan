"""Yetkilendirme dekoratörleri (G9, G14)."""
from __future__ import annotations

from functools import wraps

from flask import abort
from flask_login import current_user, login_required


def admin_required(view):
    """Giriş yapılmamışsa giriş sayfasına, admin değilse 403'e yönlendirir."""
    @wraps(view)
    @login_required
    def wrapped(*args, **kwargs):
        if not current_user.is_admin:
            abort(403)
        return view(*args, **kwargs)
    return wrapped
