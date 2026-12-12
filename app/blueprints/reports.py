"""Analiz sayfası ve aylık CSV raporları."""
from __future__ import annotations

from datetime import date, datetime

from flask import Blueprint, Response, abort, render_template, request
from flask_login import current_user, login_required

from .. import services
from ..security.audit import log_event

bp = Blueprint("reports", __name__)


@bp.route("/analysis")
@login_required
def analysis():
    return render_template("reports/analysis.html", **services.analysis_data(current_user.id))


@bp.route("/reports")
@login_required
def index():
    return render_template("reports/index.html", default_month=date.today().strftime("%Y-%m"),
                           months=services.monthly_series(current_user.id))


@bp.route("/reports/export")
@login_required
def export():
    try:
        selected = datetime.strptime(request.args.get("month", ""), "%Y-%m")
    except ValueError:
        abort(400)
    kind = request.args.get("kind", "transactions")
    if kind == "transactions":
        content = services.export_transactions_csv(current_user.id, selected.year, selected.month)
    elif kind == "invoices":
        content = services.export_invoices_csv(current_user.id, selected.year, selected.month)
    else:
        abort(400)
    log_event("report_exported", user_id=current_user.id, details={"kind": kind, "month": selected.strftime("%Y-%m")})
    filename = f"faturakalkan_{'islemler' if kind == 'transactions' else 'faturalar'}_{selected:%Y-%m}.csv"
    return Response(content, mimetype="text/csv; charset=utf-8",
                    headers={"Content-Disposition": f"attachment; filename={filename}"})
