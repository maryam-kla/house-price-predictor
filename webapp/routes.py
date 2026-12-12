"""HTML page routes: prediction, listings CRUD, history, dashboard, import/export."""

from __future__ import annotations

import math
from typing import Any

from flask import (
    Blueprint,
    Response,
    current_app,
    flash,
    redirect,
    render_template,
    request,
    url_for,
)

from house_price.config import FEATURES
from house_price.entities import Property
from house_price.exceptions import (
    DataLoadError,
    HousePriceError,
    RecordNotFoundError,
    ValidationError,
)
from house_price.export import rows_to_csv, rows_to_json
from house_price.services import HousePriceService
from house_price.utils import timestamped_filename

main_bp = Blueprint("main", __name__)
PER_PAGE = 15

DEFAULT_FORM: dict[str, Any] = {
    "location": "Lekki",
    "property_type": "Detached Duplex",
    "bedrooms": 4,
    "bathrooms": 5,
    "size_sqm": 350,
    "year_built": 2018,
    "parking_spaces": 2,
    "furnished": 0,
    "has_pool": 0,
    "has_security": 1,
}


def service() -> HousePriceService:
    return current_app.extensions["service"]


def form_data() -> dict[str, Any]:
    """Read the submitted form, treating unchecked checkboxes as 0."""
    data = request.form.to_dict()
    for field in ("furnished", "has_pool", "has_security"):
        data[field] = 1 if field in request.form else 0
    return data


def download(content: str, prefix: str, fmt: str) -> Response:
    mimetype = "text/csv" if fmt == "csv" else "application/json"
    filename = timestamped_filename(prefix, fmt)
    return Response(
        content,
        mimetype=mimetype,
        headers={"Content-Disposition": f"attachment; filename={filename}"},
    )


# ---------------------------------------------------------------- predict
@main_bp.route("/", methods=["GET", "POST"])
def index():
    values = dict(DEFAULT_FORM)
    errors: dict[str, str] = {}
    result = None
    comparables: list[Property] = []
    if request.method == "POST":
        values = form_data()
        try:
            result = service().predict(values, save=True, note=values.get("note", ""))
            comparables = service().comparable_listings(values)
        except ValidationError as exc:
            errors = exc.errors
            flash("Please correct the highlighted fields.", "danger")
        except HousePriceError as exc:
            flash(f"Prediction failed: {exc}", "danger")
    info = service().model.info
    return render_template(
        "index.html", values=values, errors=errors, result=result, comparables=comparables, info=info
    )


# --------------------------------------------------------------- listings
@main_bp.route("/properties")
def properties():
    args = request.args
    page_arg = args.get("page", "1")
    page = max(int(page_arg), 1) if page_arg.isdigit() else 1
    sort = args.get("sort", "id")
    order = args.get("order", "desc")
    min_bed = args.get("min_bedrooms", "")
    items, total = service().properties.search(
        text=args.get("q", "").strip(),
        location=args.get("location", ""),
        property_type=args.get("property_type", ""),
        min_bedrooms=int(min_bed) if min_bed.isdigit() else None,
        sort=sort,
        descending=order != "asc",
        limit=PER_PAGE,
        offset=(page - 1) * PER_PAGE,
    )
    pages = max(math.ceil(total / PER_PAGE), 1)
    return render_template(
        "properties.html", items=items, total=total, page=page, pages=pages, sort=sort, order=order, args=args
    )


@main_bp.route("/properties/new", methods=["GET", "POST"])
def property_new():
    values: dict[str, Any] = {**DEFAULT_FORM, "title": "", "price": ""}
    errors: dict[str, str] = {}
    if request.method == "POST":
        values = form_data()
        try:
            prop = service().properties.create(Property.from_dict(values))
            flash(f"Listing “{prop.title}” added.", "success")
            return redirect(url_for("main.property_detail", property_id=prop.id))
        except ValidationError as exc:
            errors = exc.errors
            flash("Please correct the highlighted fields.", "danger")
        except HousePriceError as exc:
            flash(f"Could not save the listing: {exc}", "danger")
    return render_template("property_form.html", values=values, errors=errors, mode="new")


@main_bp.route("/properties/<int:property_id>")
def property_detail(property_id: int):
    try:
        prop = service().properties.get(property_id)
    except RecordNotFoundError:
        flash("That listing does not exist.", "warning")
        return redirect(url_for("main.properties"))
    check = None
    try:
        check = service().price_check(prop)
    except HousePriceError as exc:
        flash(f"Price check unavailable: {exc}", "warning")
    return render_template("property_detail.html", prop=prop, check=check)


@main_bp.route("/properties/<int:property_id>/edit", methods=["GET", "POST"])
def property_edit(property_id: int):
    try:
        prop = service().properties.get(property_id)
    except RecordNotFoundError:
        flash("That listing does not exist.", "warning")
        return redirect(url_for("main.properties"))
    values = prop.to_dict()
    errors: dict[str, str] = {}
    if request.method == "POST":
        values = {**form_data(), "id": property_id}
        try:
            service().properties.update(property_id, Property.from_dict(values))
            flash("Listing updated.", "success")
            return redirect(url_for("main.property_detail", property_id=property_id))
        except ValidationError as exc:
            errors = exc.errors
            flash("Please correct the highlighted fields.", "danger")
        except HousePriceError as exc:
            flash(f"Could not update the listing: {exc}", "danger")
    return render_template("property_form.html", values=values, errors=errors, mode="edit", prop=prop)


@main_bp.route("/properties/<int:property_id>/delete", methods=["POST"])
def property_delete(property_id: int):
    try:
        service().properties.delete(property_id)
        flash("Listing deleted.", "success")
    except RecordNotFoundError:
        flash("That listing does not exist.", "warning")
    return redirect(url_for("main.properties"))


@main_bp.route("/properties/export.<fmt>")
def properties_export(fmt: str):
    if fmt not in ("csv", "json"):
        flash("Unsupported export format.", "danger")
        return redirect(url_for("main.properties"))
    rows = [p.to_dict() for p in service().properties.all()]
    content = rows_to_csv(rows, ["id", "title", *FEATURES, "price", "created_at"]) if fmt == "csv" else rows_to_json(rows)
    return download(content, "properties", fmt)


@main_bp.route("/properties/import", methods=["GET", "POST"])
def properties_import():
    report = None
    if request.method == "POST":
        upload = request.files.get("file")
        if upload is None or not upload.filename:
            flash("Choose a CSV file to upload.", "danger")
        elif not upload.filename.lower().endswith(".csv"):
            flash("Only .csv files are accepted.", "danger")
        else:
            try:
                report = service().import_listings(upload.stream)
                flash(f"Imported {report.rows_kept} listings.", "success" if report.rows_kept else "warning")
            except (DataLoadError, HousePriceError) as exc:
                flash(f"Import failed: {exc}", "danger")
    return render_template("import.html", report=report, columns=["title", *FEATURES, "price"])


# ------------------------------------------------------------ predictions
@main_bp.route("/predictions")
def predictions():
    rows = service().predictions.recent(limit=200)
    return render_template("predictions.html", rows=rows)


@main_bp.route("/predictions/<int:prediction_id>/note", methods=["POST"])
def prediction_note(prediction_id: int):
    try:
        service().predictions.update_note(prediction_id, request.form.get("note", ""))
        flash("Note saved.", "success")
    except ValidationError as exc:
        flash(f"Note not saved: {exc}", "danger")
    except RecordNotFoundError:
        flash("That prediction does not exist.", "warning")
    return redirect(url_for("main.predictions"))


@main_bp.route("/predictions/<int:prediction_id>/delete", methods=["POST"])
def prediction_delete(prediction_id: int):
    try:
        service().predictions.delete(prediction_id)
        flash("Prediction deleted.", "success")
    except RecordNotFoundError:
        flash("That prediction does not exist.", "warning")
    return redirect(url_for("main.predictions"))


@main_bp.route("/predictions/clear", methods=["POST"])
def predictions_clear():
    count = service().predictions.delete_all()
    flash(f"Deleted {count} predictions.", "success")
    return redirect(url_for("main.predictions"))


@main_bp.route("/predictions/export.<fmt>")
def predictions_export(fmt: str):
    if fmt not in ("csv", "json"):
        flash("Unsupported export format.", "danger")
        return redirect(url_for("main.predictions"))
    rows = service().predictions.list_rows(order_by="id ASC")
    content = rows_to_csv(rows) if fmt == "csv" else rows_to_json(rows)
    return download(content, "predictions", fmt)


# -------------------------------------------------------------- dashboard
@main_bp.route("/dashboard")
def dashboard():
    info = service().model.info
    stats = service().properties.stats()
    return render_template("dashboard.html", info=info, stats=stats)


@main_bp.route("/model/retrain", methods=["POST"])
def retrain():
    try:
        info = service().retrain(include_listings=True)
        flash(
            f"Model retrained on {info['n_samples']:,} rows. Selected {info['model_name']} "
            f"(R² {info['metrics']['r2']:.3f}).",
            "success",
        )
    except HousePriceError as exc:
        flash(f"Retraining failed: {exc}", "danger")
    return redirect(url_for("main.dashboard"))


@main_bp.route("/about")
def about():
    return render_template("about.html", info=service().model.info)
