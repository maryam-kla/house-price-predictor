# House Price Prediction System

**Group I · Department of Computer Science · Python Project Assignment**

A web application that predicts the market price of residential property in Lagos, Nigeria. It uses a machine-learning regression model trained on location, property type, number of bedrooms and bathrooms, floor size, age and amenities. Users can get instant price estimates, manage property listings, check whether an asking price is fair, review their prediction history and explore the market on an interactive dashboard.

> **Live demo:** _add the deployed link here_
> **Repository:** https://github.com/maryam-kla/house-price-predictor

![Prediction page](docs/images/screen_predict.png)

---

## Features

| Area | What it does |
| --- | --- |
| **Price prediction** | Enter a property's details and get an estimated price with a likely range (about 80% of test prices fell inside it during testing). Similar listings in the same area are shown alongside. |
| **Machine learning** | Trains and compares three regression algorithms (Ridge Regression, Random Forest, Gradient Boosting), keeps the most accurate one, checks it with 5-fold cross-validation and saves it to disk. |
| **Listings (CRUD)** | Create, view, edit and delete property listings stored in SQLite. Search, filter by location, type and bedrooms, sort and paginate. |
| **Price check** | Each listing shows whether its asking price is *below market*, *fair* or *above market* compared with the model's estimate. |
| **Prediction history (CRUD)** | Every prediction is saved. Add or edit notes, delete single records or clear the history. |
| **File handling** | Import listings from CSV (every row validated, bad rows reported). Export listings and predictions to CSV or JSON. |
| **Dashboard** | Key metrics and interactive charts: price by location and property type, feature importance, model comparison, actual vs predicted. |
| **Retraining** | Retrain the model from the dashboard using the base dataset plus all saved listings. |
| **REST API** | JSON endpoints for predictions, listings and model information. |
| **Validation and errors** | All input from forms, CSV files and the API passes through one validator. Clear field-level error messages; custom exception classes; friendly error pages. |
| **Security** | CSRF protection on all forms, parameterised SQL queries, upload size limit, secret key from environment. |

## Model performance

Results on a held-out test set of 400 properties (20% of the data):

| Algorithm | R² | Mean absolute error | Mean % error |
| --- | --- | --- | --- |
| Ridge Regression | 0.959 | ₦19.2M | 12.8% |
| Random Forest | 0.949 | ₦23.0M | 13.5% |
| **Gradient Boosting (selected)** | **0.976** | **₦14.7M** | **8.6%** |

5-fold cross-validated R² of the selected model: **0.968 ± 0.003**.

The most important features are size (≈56%) and location (≈37%), followed by year built and the number of bathrooms.

![Feature importance](docs/images/feature_importance.png)

## Technology

- **Python 3.10+**
- **Flask** (web framework) with Jinja2 templates and **Bootstrap 5**
- **scikit-learn**, **pandas**, **NumPy** (machine learning and data handling)
- **SQLite** (database, via Python's built-in `sqlite3`)
- **Matplotlib** and **Seaborn** (report charts), **Chart.js** (interactive dashboard)
- **pytest** (automated tests)
- **Gunicorn** (production server)

Bootstrap, Bootstrap Icons and Chart.js are bundled in `webapp/static/vendor/`, so the app works without an internet connection.

## Getting started

### 1. Requirements

Python 3.10 or newer and `pip`.

### 2. Install

```bash
git clone <repository-url>
cd house-price-predictor
python -m venv venv
# Windows:  venv\Scripts\activate
# macOS/Linux:  source venv/bin/activate
pip install -r requirements.txt
```

### 3. Train the model (optional)

The app trains the model automatically the first time it starts, but you can train it yourself to see the comparison table:

```bash
python -m scripts.train            # train and save the model
python -m scripts.train --charts   # also regenerate the charts in docs/images
```

### 4. Run

```bash
python run.py
```

Open <http://127.0.0.1:5000>. On first start the app creates the SQLite database in `instance/` and adds 60 sample listings.

### 5. Run the tests

```bash
python -m pytest
```

83 tests cover validation, the domain classes, the database CRUD operations, the model, the service layer, file import/export, every web page and every API endpoint.

## Project structure

```
house-price-predictor/
├── house_price/              Core package (no web code)
│   ├── config.py             Paths, feature lists, allowed values, limits
│   ├── exceptions.py         Custom exception hierarchy
│   ├── validation.py         Input validation and type conversion
│   ├── entities.py           PropertyFeatures and Property classes
│   ├── database.py           SQLite: Database, BaseRepository and subclasses
│   ├── data_loader.py        CSV loading and cleaning
│   ├── model.py              BasePriceModel and HousePriceModel (ML)
│   ├── services.py           HousePriceService: ties everything together
│   ├── export.py             CSV / JSON export
│   ├── visualization.py      Matplotlib/Seaborn charts
│   └── utils.py              Formatting helpers
├── webapp/                   Flask web interface
│   ├── __init__.py           Application factory, CSRF, error handlers
│   ├── routes.py             HTML pages
│   ├── api.py                JSON REST API
│   ├── templates/            Jinja2 templates
│   └── static/               CSS, JavaScript, bundled libraries
├── scripts/
│   ├── generate_dataset.py   Builds data/housing_data.csv
│   └── train.py              Command-line training
├── data/housing_data.csv     Training dataset (2,000 properties)
├── tests/                    pytest test suite
├── docs/                     User guide, technical docs, charts
├── run.py                    Development server
├── wsgi.py                   Production entry point (Gunicorn)
├── requirements.txt
├── Procfile, render.yaml     Deployment configuration
└── README.md
```

## Object-oriented design

| Concept | Where it is used |
| --- | --- |
| **Classes and objects** | `PropertyFeatures`, `Property`, `Database`, `PropertyRepository`, `PredictionRepository`, `HousePriceModel`, `HousePriceService`, `PropertyValidator`, `CleaningReport` |
| **Encapsulation** | `PropertyFeatures` and `Property` keep their data in private attributes exposed through read-only properties; every object is validated when created, so an invalid property cannot exist. |
| **Inheritance** | `Property` extends `PropertyFeatures`. `PropertyRepository` and `PredictionRepository` extend `BaseRepository`. `HousePriceModel` implements the abstract `BasePriceModel`. All custom errors inherit from `HousePriceError`. |
| **Abstraction** | `BasePriceModel` is an abstract base class defining `train`, `predict` and `is_trained`. |
| **Polymorphism** | Repository subclasses reuse the shared `delete`, `get_row`, `list_rows` and `count` methods for different tables. |

See [docs/TECHNICAL.md](docs/TECHNICAL.md) for the full design, database schema and API reference, and [docs/USER_GUIDE.md](docs/USER_GUIDE.md) for step-by-step instructions.

## REST API (summary)

| Method | Endpoint | Description |
| --- | --- | --- |
| POST | `/api/predict` | Predict a price from JSON features (`"save": true` stores it) |
| GET | `/api/properties` | List listings (`?location=`, `?limit=`) |
| POST | `/api/properties` | Create a listing |
| GET / PUT / DELETE | `/api/properties/<id>` | Read, update or delete a listing |
| GET | `/api/predictions` | Saved predictions |
| GET / DELETE | `/api/predictions/<id>` | Read or delete a saved prediction |
| GET | `/api/model` | Model metrics and feature importance |
| GET | `/api/health` | Health check |

Example:

```bash
curl -X POST http://127.0.0.1:5000/api/predict \
  -H "Content-Type: application/json" \
  -d '{"location": "Lekki", "property_type": "Detached Duplex", "bedrooms": 4,
       "bathrooms": 5, "size_sqm": 350, "year_built": 2018, "parking_spaces": 2,
       "furnished": 0, "has_pool": 0, "has_security": 1}'
```

## Deployment (Render)

The repository is ready to deploy on [Render](https://render.com) (free plan):

1. Push the project to a public GitHub repository.
2. In Render, choose **New → Blueprint** and select the repository. Render reads `render.yaml`, installs the requirements, trains the model and starts Gunicorn.
3. Copy the live URL into this README and the project report.

Other platforms that support a `Procfile` (for example Railway or Heroku) work the same way. On free hosting the SQLite file is reset whenever the service restarts; the app re-creates the database and sample listings automatically.

## About the dataset

The training data (`data/housing_data.csv`) is a synthetic dataset of 2,000 Lagos properties generated by `scripts/generate_dataset.py` with a fixed random seed. It was designed to follow realistic market patterns (for example, Banana Island and Ikoyi are the most expensive areas, and price grows with size). Because it is synthetic, the estimates are for learning and demonstration and are not professional valuations. The same code works with real data: replace the CSV (same columns) and retrain.

## Group members

| S/N | Full name | Matric number | Department |
| --- | --- | --- | --- |
| 1 | _Member name_ | _Matric no._ | Computer Science |
| 2 | _Member name_ | _Matric no._ | Computer Science |
| 3 | _Member name_ | _Matric no._ | Computer Science |
| 4 | _Member name_ | _Matric no._ | Computer Science |
| 5 | _Member name_ | _Matric no._ | Computer Science |
