"""Tests for the Flask web pages, forms and JSON API."""

import io

import pytest

from tests.conftest import VALID_FEATURES, VALID_LISTING, csrf_from


@pytest.mark.parametrize("url", ["/", "/properties", "/properties/new", "/predictions", "/dashboard", "/about", "/properties/import"])
def test_pages_load(client, url):
    assert client.get(url).status_code == 200


def test_forms_list_every_location_and_type(client):
    from house_price.config import LOCATIONS, PROPERTY_TYPES

    for url in ("/", "/properties/new"):
        html = client.get(url).get_data(as_text=True)
        assert all(f'value="{loc}"' in html for loc in LOCATIONS)
        assert all(f'value="{t}"' in html for t in PROPERTY_TYPES)
        assert 'value="Lekki" selected' in html


def test_unknown_page_returns_404(client):
    assert client.get("/does-not-exist").status_code == 404
    assert client.get("/api/does-not-exist").get_json() == {"error": "Not found"}


def test_post_without_csrf_token_is_rejected(client):
    assert client.post("/", data=VALID_FEATURES).status_code == 400


def test_prediction_form(client):
    token = csrf_from(client)
    data = {**VALID_FEATURES, "csrf_token": token, "has_security": "1"}
    data.pop("furnished")
    data.pop("has_pool")
    html = client.post("/", data=data).get_data(as_text=True)
    assert "Estimated price" in html
    assert "Lekki" in client.get("/predictions").get_data(as_text=True)


def test_prediction_form_shows_errors(client):
    token = csrf_from(client)
    html = client.post("/", data={**VALID_FEATURES, "bedrooms": "abc", "csrf_token": token}).get_data(as_text=True)
    assert "Please correct the highlighted fields" in html
    assert "is-invalid" in html


def test_listing_crud_through_forms(client, app):
    token = csrf_from(client, "/properties/new")
    resp = client.post("/properties/new", data={**VALID_LISTING, "title": "Test listing", "csrf_token": token})
    assert resp.status_code == 302
    detail_url = resp.headers["Location"]
    html = client.get(detail_url).get_data(as_text=True)
    assert "Test listing" in html and "Price check" in html

    prop_id = int(detail_url.rstrip("/").split("/")[-1])
    resp = client.post(f"/properties/{prop_id}/edit", data={**VALID_LISTING, "title": "Renamed", "csrf_token": token})
    assert resp.status_code == 302
    assert "Renamed" in client.get(detail_url).get_data(as_text=True)

    resp = client.post(f"/properties/{prop_id}/delete", data={"csrf_token": token}, follow_redirects=True)
    assert "Listing deleted" in resp.get_data(as_text=True)
    assert client.get(f"/api/properties/{prop_id}").status_code == 404


def test_listing_filters_and_export(client):
    assert client.get("/properties?location=Lekki&sort=price&order=asc&page=2").status_code == 200
    csv_resp = client.get("/properties/export.csv")
    assert csv_resp.mimetype == "text/csv"
    assert csv_resp.get_data(as_text=True).startswith("id,title,location")
    assert client.get("/properties/export.json").is_json
    assert client.get("/properties/export.xml").status_code == 302


def test_csv_import_page(client):
    token = csrf_from(client, "/properties/import")
    csv_text = "title,location,property_type,bedrooms,bathrooms,size_sqm,year_built,parking_spaces,furnished,has_pool,has_security,price\n" \
               "Imported home,Yaba,Flat,2,2,90,2015,1,0,0,1,45000000\n" \
               "Broken,Yaba,Flat,abc,2,90,2015,1,0,0,1,45000000\n"
    data = {"csrf_token": token, "file": (io.BytesIO(csv_text.encode()), "homes.csv")}
    html = client.post("/properties/import", data=data, content_type="multipart/form-data").get_data(as_text=True)
    assert "Imported 1 listings" in html
    assert "bedrooms" in html  # error reported for the bad row


def test_import_rejects_non_csv(client):
    token = csrf_from(client, "/properties/import")
    data = {"csrf_token": token, "file": (io.BytesIO(b"x"), "homes.txt")}
    html = client.post("/properties/import", data=data, content_type="multipart/form-data").get_data(as_text=True)
    assert "Only .csv files" in html


def test_prediction_note_delete_and_clear(client):
    token = csrf_from(client)
    client.post("/", data={**VALID_FEATURES, "csrf_token": token})
    pred_id = client.get("/api/predictions").get_json()["items"][0]["id"]
    client.post(f"/predictions/{pred_id}/note", data={"note": "follow up", "csrf_token": token})
    assert client.get(f"/api/predictions/{pred_id}").get_json()["note"] == "follow up"
    client.post(f"/predictions/{pred_id}/delete", data={"csrf_token": token})
    assert client.get(f"/api/predictions/{pred_id}").status_code == 404
    client.post("/", data={**VALID_FEATURES, "csrf_token": token})
    client.post("/predictions/clear", data={"csrf_token": token})
    assert client.get("/api/predictions").get_json()["items"] == []
    assert client.get("/predictions/export.csv").status_code == 200


# ----------------------------------------------------------------- API
def test_api_health_and_model(client):
    assert client.get("/api/health").get_json()["status"] == "ok"
    info = client.get("/api/model").get_json()
    assert info["metrics"]["r2"] > 0.9
    assert "test_actual" not in info
    data = client.get("/api/dashboard-data").get_json()
    assert len(data["price_by_location"]["labels"]) > 5


def test_api_predict(client):
    resp = client.post("/api/predict", json={**VALID_FEATURES, "save": "true"})
    assert resp.status_code == 200
    body = resp.get_json()
    assert body["predicted_price"] > 0 and "id" in body


def test_api_predict_validation_errors(client):
    resp = client.post("/api/predict", json={"location": "Mars"})
    assert resp.status_code == 400
    assert "location" in resp.get_json()["fields"]
    assert client.post("/api/predict", data="not json").status_code == 400


def test_api_property_crud(client):
    resp = client.post("/api/properties", json=VALID_LISTING)
    assert resp.status_code == 201
    prop_id = resp.get_json()["id"]
    assert client.get(f"/api/properties/{prop_id}").get_json()["title"] == VALID_LISTING["title"]
    resp = client.put(f"/api/properties/{prop_id}", json={**VALID_LISTING, "price": 250_000_000})
    assert resp.get_json()["price"] == 250_000_000
    assert client.put("/api/properties/99999", json=VALID_LISTING).status_code == 404
    assert client.delete(f"/api/properties/{prop_id}").status_code == 204
    assert client.delete(f"/api/properties/{prop_id}").status_code == 404


def test_api_list_properties_limit(client):
    body = client.get("/api/properties?limit=3").get_json()
    assert len(body["items"]) == 3 and body["total"] >= 3
    assert client.get("/api/properties?limit=abc").status_code == 400
    assert client.get("/api/properties?limit=0").status_code == 400


def test_retrain_from_dashboard(client):
    token = csrf_from(client, "/dashboard")
    resp = client.post("/model/retrain", data={"csrf_token": token}, follow_redirects=True)
    assert "Model retrained" in resp.get_data(as_text=True)
