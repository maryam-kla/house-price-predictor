"""JSON REST API.

Endpoints
---------
POST   /api/predict               predict a price from JSON features
GET    /api/properties            list listings (supports ?location=&limit=)
POST   /api/properties            create a listing
GET    /api/properties/<id>       read one listing
PUT    /api/properties/<id>       update a listing
DELETE /api/properties/<id>       delete a listing
GET    /api/predictions           saved predictions (supports ?limit=)
GET    /api/predictions/<id>      one saved prediction
DELETE /api/predictions/<id>      delete a saved prediction
GET    /api/model                 model metrics and feature importances
GET    /api/health                health check for hosting platforms
GET    /api/dashboard-data        data for the dashboard charts
"""

from __future__ import annotations

from flask import Blueprint, current_app, jsonify, request

from house_price.entities import Property
from house_price.exceptions import HousePriceError, RecordNotFoundError, ValidationError
from house_price.services import HousePriceService
from house_price.validation import to_bool

api_bp = Blueprint("api", __name__)


def service() -> HousePriceService:
    return current_app.extensions["service"]


def json_body() -> dict:
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        raise ValidationError({"body": "must be a JSON object"})
    return data


def _limit_arg(default: int, maximum: int = 500) -> int:
    """Read ``?limit=`` as a positive whole number no larger than ``maximum``."""
    raw = request.args.get("limit", str(default))
    try:
        limit = int(raw)
    except ValueError:
        raise ValidationError({"limit": "must be a whole number"}) from None
    if limit < 1:
        raise ValidationError({"limit": "must be at least 1"})
    return min(limit, maximum)


@api_bp.errorhandler(ValidationError)
def handle_validation(exc: ValidationError):
    return jsonify(error="Validation failed", fields=exc.errors), 400


@api_bp.errorhandler(RecordNotFoundError)
def handle_not_found(exc: RecordNotFoundError):
    return jsonify(error=str(exc)), 404


@api_bp.errorhandler(HousePriceError)
def handle_app_error(exc: HousePriceError):
    return jsonify(error=str(exc)), 500


@api_bp.post("/predict")
def predict():
    data = json_body()
    try:
        save = to_bool(data.pop("save", False))
    except ValueError:
        raise ValidationError({"save": "must be true or false"}) from None
    return jsonify(service().predict(data, save=save))


@api_bp.get("/properties")
def list_properties():
    limit = _limit_arg(default=100)
    items, total = service().properties.search(location=request.args.get("location", ""), limit=limit)
    return jsonify(total=total, items=[p.to_dict() for p in items])


@api_bp.post("/properties")
def create_property():
    prop = service().properties.create(Property.from_dict(json_body()))
    return jsonify(prop.to_dict()), 201


@api_bp.get("/properties/<int:property_id>")
def get_property(property_id: int):
    return jsonify(service().properties.get(property_id).to_dict())


@api_bp.put("/properties/<int:property_id>")
def update_property(property_id: int):
    service().properties.get(property_id)  # 404 if missing
    prop = service().properties.update(property_id, Property.from_dict(json_body()))
    return jsonify(prop.to_dict())


@api_bp.delete("/properties/<int:property_id>")
def delete_property(property_id: int):
    service().properties.delete(property_id)
    return "", 204


@api_bp.get("/predictions")
def list_predictions():
    limit = _limit_arg(default=50)
    return jsonify(items=service().predictions.recent(limit=limit))


@api_bp.get("/predictions/<int:prediction_id>")
def get_prediction(prediction_id: int):
    return jsonify(service().predictions.get_row(prediction_id))


@api_bp.delete("/predictions/<int:prediction_id>")
def delete_prediction(prediction_id: int):
    service().predictions.delete(prediction_id)
    return "", 204


@api_bp.get("/health")
def health():
    svc = service()
    return jsonify(status="ok", listings=svc.properties.count(), model=svc.model.info.get("model_name"))


@api_bp.get("/model")
def model_info():
    info = service().model.info
    info.pop("test_actual", None)
    info.pop("test_predicted", None)
    return jsonify(info)


@api_bp.get("/dashboard-data")
def dashboard_data():
    info = service().model.info
    df = service().training_data(include_listings=False)
    by_loc = df.groupby("location")["price"].median().sort_values(ascending=False)
    by_type = df.groupby("property_type")["price"].median().sort_values(ascending=False)
    step = max(len(info.get("test_actual", [])) // 250, 1)  # keep the scatter light
    return jsonify(
        price_by_location={"labels": by_loc.index.tolist(), "values": by_loc.round(-3).tolist()},
        price_by_type={"labels": by_type.index.tolist(), "values": by_type.round(-3).tolist()},
        feature_importances=info.get("feature_importances", {}),
        comparison=info.get("comparison", {}),
        actual_vs_predicted=[
            {"x": a, "y": p}
            for a, p in list(zip(info.get("test_actual", []), info.get("test_predicted", [])))[::step]
        ],
    )
