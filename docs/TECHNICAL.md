# Technical Documentation

## 1. Architecture

The system has three layers. Lower layers never import from higher ones, so the core logic can be used and tested without the web interface.

```
┌──────────────────────────────────────────────────────────────┐
│  Presentation      webapp/  (Flask)                          │
│  routes.py (HTML pages) · api.py (JSON) · templates · static │
├──────────────────────────────────────────────────────────────┤
│  Service           house_price/services.py                   │
│  HousePriceService: predict, price check, import, retrain    │
├───────────────┬───────────────┬──────────────┬───────────────┤
│  Domain       │  Persistence  │  ML          │  Files        │
│  entities.py  │  database.py  │  model.py    │  data_loader  │
│  validation.py│  (SQLite)     │  (sklearn)   │  export.py    │
└───────────────┴───────────────┴──────────────┴───────────────┘
        config.py · exceptions.py · utils.py (shared by all)
```

A request flows like this, for example when a user predicts a price:

1. `routes.index` reads the form and calls `HousePriceService.predict`.
2. The service builds a `PropertyFeatures` object, which runs `PropertyValidator` (raises `ValidationError` if anything is wrong).
3. `HousePriceModel.predict` turns the object into a one-row DataFrame and runs the saved scikit-learn pipeline.
4. `PredictionRepository.create` stores the inputs and result in SQLite.
5. The route renders `index.html` with the result.

## 2. Classes

| Class | Module | Responsibility |
| --- | --- | --- |
| `HousePriceError` and subclasses `ValidationError`, `DatabaseError`, `RecordNotFoundError`, `ModelNotTrainedError`, `DataLoadError` | `exceptions.py` | Application-specific errors. `ValidationError.errors` maps each field to a message. |
| `PropertyValidator` | `validation.py` | Converts and checks raw input; collects every problem into one `ValidationError`. |
| `PropertyFeatures` | `entities.py` | The ten model features of a property. Private data, read-only properties, validated on creation. |
| `Property(PropertyFeatures)` | `entities.py` | Adds title, asking price, id and creation time; `price_per_sqm` property. |
| `Database` | `database.py` | Opens SQLite connections, creates the schema, commits or rolls back transactions. |
| `BaseRepository` | `database.py` | Generic insert/update/get/list/count/delete for one table. |
| `PropertyRepository(BaseRepository)` | `database.py` | Listing CRUD, search with filters, sorting and pagination, bulk insert, statistics. |
| `PredictionRepository(BaseRepository)` | `database.py` | Stores predictions; only the note can be edited. |
| `CleaningReport` (dataclass) | `data_loader.py` | Counts of rows read, kept, duplicated and invalid. |
| `BasePriceModel` (abstract) | `model.py` | Interface: `train`, `predict`, `is_trained`. |
| `HousePriceModel(BasePriceModel)` | `model.py` | Trains and compares algorithms, saves/loads with joblib, predicts with a range. |
| `HousePriceService` | `services.py` | Coordinates repositories, model and files for the web app and scripts. |

### Exception handling

- Database errors from `sqlite3` are caught in `Database.connection()`, the transaction is rolled back and a `DatabaseError` is raised.
- Missing records raise `RecordNotFoundError`; web routes turn this into a friendly message and the API into HTTP 404.
- `ValidationError` becomes highlighted form fields in the web pages and HTTP 400 with a `fields` object in the API.
- File problems (missing file, empty file, bad encoding, missing columns) raise `DataLoadError`.
- A corrupt or incompatible saved model raises `HousePriceError`; a missing one triggers automatic training.
- Flask error handlers render custom pages for 400, 404, 413 (file too large) and 500.

## 3. Database schema (SQLite)

```sql
CREATE TABLE properties (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    title           TEXT    NOT NULL,
    location        TEXT    NOT NULL,
    property_type   TEXT    NOT NULL,
    bedrooms        INTEGER NOT NULL CHECK (bedrooms > 0),
    bathrooms       INTEGER NOT NULL CHECK (bathrooms > 0),
    size_sqm        REAL    NOT NULL CHECK (size_sqm > 0),
    year_built      INTEGER NOT NULL,
    parking_spaces  INTEGER NOT NULL DEFAULT 0,
    furnished       INTEGER NOT NULL DEFAULT 0,
    has_pool        INTEGER NOT NULL DEFAULT 0,
    has_security    INTEGER NOT NULL DEFAULT 0,
    price           REAL    NOT NULL CHECK (price > 0),
    created_at      TEXT    NOT NULL
);

CREATE TABLE predictions (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    location        TEXT    NOT NULL,
    property_type   TEXT    NOT NULL,
    bedrooms        INTEGER NOT NULL,
    bathrooms       INTEGER NOT NULL,
    size_sqm        REAL    NOT NULL,
    year_built      INTEGER NOT NULL,
    parking_spaces  INTEGER NOT NULL,
    furnished       INTEGER NOT NULL,
    has_pool        INTEGER NOT NULL,
    has_security    INTEGER NOT NULL,
    predicted_price REAL    NOT NULL,
    lower_bound     REAL    NOT NULL,
    upper_bound     REAL    NOT NULL,
    model_name      TEXT    NOT NULL,
    note            TEXT    NOT NULL DEFAULT '',
    created_at      TEXT    NOT NULL DEFAULT (datetime('now', 'localtime'))
);
```

All queries use `?` placeholders. Sort columns are checked against a whitelist, so user input is never inserted into SQL text.

### CRUD summary

| Operation | Listings | Predictions |
| --- | --- | --- |
| Create | Add form, CSV import, `POST /api/properties` | Predict form, `POST /api/predict` with `save` |
| Read | Listings page, detail page, `GET /api/properties[/<id>]` | History page, `GET /api/predictions[/<id>]` |
| Update | Edit form, `PUT /api/properties/<id>` | Edit note on History page |
| Delete | Delete button, `DELETE /api/properties/<id>` | Delete / Clear all, `DELETE /api/predictions/<id>` |

## 4. Machine-learning pipeline

### Data

`data/housing_data.csv` has 2,000 rows and these columns:

| Column | Type | Description |
| --- | --- | --- |
| location | categorical (15 values) | Lagos area |
| property_type | categorical (6 values) | Flat, Terrace, Semi-Detached Duplex, Detached Duplex, Bungalow, Penthouse |
| bedrooms, bathrooms | integer | Room counts |
| size_sqm | number | Floor area in square metres |
| year_built | integer | Construction year |
| parking_spaces | integer | Parking spaces |
| furnished, has_pool, has_security | 0/1 | Amenities |
| price | number | Target: price in Naira |

The dataset is synthetic. `scripts/generate_dataset.py` creates it from a base price per square metre for each location, multiplied by factors for property type, rooms, age, parking and amenities, plus 8% random noise. A fixed seed makes it reproducible.

### Cleaning

`data_loader.clean_dataset` normalises column names, removes duplicates and validates every row with `PropertyValidator` (the same rules as the web forms). Invalid rows are dropped and reported.

### Pre-processing

A scikit-learn `ColumnTransformer`:

- `OneHotEncoder(handle_unknown="ignore")` for `location` and `property_type`
- `StandardScaler` for the numeric and 0/1 features

House prices are right-skewed, so the regressor is wrapped in a `TransformedTargetRegressor` that learns `log(1 + price)` and converts predictions back with `exp(x) - 1`.

### Training and selection

1. Split 80% training / 20% test (`random_state=42`).
2. Fit three candidates in identical pipelines:
   - `Ridge(alpha=1.0)`
   - `RandomForestRegressor(n_estimators=200, min_samples_leaf=2)`
   - `GradientBoostingRegressor(n_estimators=400, learning_rate=0.05, max_depth=4, subsample=0.9)`
3. Score each on the test set with R², MAE, RMSE and MAPE; select the highest R².
4. Run 5-fold cross-validation on the selected algorithm.
5. Compute the 10th and 90th percentiles of the test-set errors in log space. These give the "likely range" (about 80% coverage).
6. Compute feature importances, summing one-hot columns back to their original feature.
7. Refit the selected algorithm on all the data and save it with joblib, together with the metrics.

### Results

| Algorithm | R² | MAE | RMSE | MAPE |
| --- | --- | --- | --- | --- |
| Ridge Regression | 0.959 | ₦19.2M | ₦38.8M | 12.8% |
| Random Forest | 0.949 | ₦23.0M | ₦43.2M | 13.5% |
| **Gradient Boosting** | **0.976** | **₦14.7M** | **₦29.5M** | **8.6%** |

Cross-validated R² for Gradient Boosting: 0.968 ± 0.003. Feature importance: size 56.4%, location 36.9%, year built 2.7%, bathrooms 1.4%, property type 1.2%, others below 1%.

Charts of these results are in `docs/images/` and can be regenerated with `python -m scripts.train --charts`.

## 5. REST API reference

All endpoints accept and return JSON. Errors return `{"error": "..."}` and, for validation problems, a `fields` object.

### `POST /api/predict`

Request body: the ten features (`location`, `property_type`, `bedrooms`, `bathrooms`, `size_sqm`, `year_built`, optional `parking_spaces`, `furnished`, `has_pool`, `has_security`) and optional `"save": true`.

Response `200`:

```json
{
  "location": "Lekki", "property_type": "Detached Duplex", "bedrooms": 4,
  "bathrooms": 5, "size_sqm": 350.0, "year_built": 2018, "parking_spaces": 2,
  "furnished": 0, "has_pool": 0, "has_security": 1,
  "predicted_price": 239658000.0, "lower_bound": 208300000.0,
  "upper_bound": 278300000.0, "model_name": "Gradient Boosting"
}
```

Response `400`:

```json
{"error": "Validation failed", "fields": {"location": "must be one of: Ikoyi, ..."}}
```

### Listings

| Method | Path | Body | Success |
| --- | --- | --- | --- |
| GET | `/api/properties?location=&limit=` | | `200 {"total": n, "items": [...]}` |
| POST | `/api/properties` | title, price and the ten features | `201` listing |
| GET | `/api/properties/<id>` | | `200` listing, or `404` |
| PUT | `/api/properties/<id>` | full listing | `200` listing, or `404` |
| DELETE | `/api/properties/<id>` | | `204`, or `404` |

### Predictions, model and health

| Method | Path | Success |
| --- | --- | --- |
| GET | `/api/predictions?limit=` | `200 {"items": [...]}` |
| GET | `/api/predictions/<id>` | `200` prediction, or `404` |
| DELETE | `/api/predictions/<id>` | `204`, or `404` |
| GET | `/api/model` | `200` model name, metrics, comparison, feature importances |
| GET | `/api/dashboard-data` | `200` data for the dashboard charts |
| GET | `/api/health` | `200 {"status": "ok", ...}` |

## 6. Security

- **CSRF protection:** each session gets a random token; every HTML form includes it and every form POST is rejected (HTTP 400) without a matching token. The JSON API does not use cookie authentication and is exempt.
- **SQL injection:** parameterised queries everywhere; sort columns are whitelisted.
- **Uploads:** only `.csv` files, maximum 5 MB (`MAX_CONTENT_LENGTH`).
- **Secrets:** `SECRET_KEY` is read from the environment (Render generates one automatically).
- **Output escaping:** Jinja2 escapes all values in templates.

## 7. Configuration

| Environment variable | Default | Purpose |
| --- | --- | --- |
| `SECRET_KEY` | development value | Signs session cookies. Set it in production. |
| `HPP_INSTANCE_DIR` | `instance/` | Folder for the database, model and exports |
| `HPP_DB_PATH` | `instance/house_prices.db` | SQLite database file |
| `HPP_MODEL_PATH` | `instance/model.joblib` | Saved model file |
| `PORT` | 5000 | Port for `run.py` and Gunicorn |
| `FLASK_DEBUG` | 0 | Set to 1 for the debugger and auto-reload (development only) |

## 8. Testing

`python -m pytest` runs 83 tests in about 20 seconds. The model is trained once per test run and copied for each test; every test uses its own temporary or in-memory database.

| File | Covers |
| --- | --- |
| `test_validation.py` | Type conversion, ranges, choices, cross-field rules, error collection |
| `test_entities.py` | Object creation, read-only attributes, inheritance, error reporting |
| `test_database.py` | Create, read, update, delete, search, sorting, pagination, SQL-injection guard, statistics, persistence |
| `test_model.py` | Metrics, untrained-model errors, accuracy, sensible predictions, save/load, corrupt files |
| `test_services.py` | Dataset cleaning, predictions, seeding, price check, comparables, CSV import, export helpers, formatting |
| `test_web.py` | Every page, forms, CSRF, listing CRUD, import/export, history actions, every API endpoint, retraining |

The suite passes on Python 3.10 and Python 3.13.

## 9. Limitations and future work

- The dataset is synthetic. Collecting real listings (for example from property websites, with permission) would make estimates meaningful for real decisions.
- SQLite suits a single server; a multi-user deployment should move to PostgreSQL (only `database.py` would change).
- Possible additions: user accounts, map view of listings, more locations outside Lagos, model explanations per prediction (for example SHAP values), and scheduled retraining.
