"""Panel (dashboard)."""
from flask import Blueprint, render_template
from flask_login import current_user, login_required

from ..services import dashboard_data

bp = Blueprint("dashboard", __name__)


@bp.route("/")
@login_required
def index():
    return render_template("dashboard.html", **dashboard_data(current_user.id))
