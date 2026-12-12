"""Application service layer.

``HousePriceService`` connects the model, the database and file handling so
the web interface and command-line scripts share the same logic.
"""

from __future__ import annotations

import logging
from pathlib import Path
from typing import IO, Any

import pandas as pd

from house_price.config import DATA_PATH, FEATURES, MODEL_PATH, TARGET
from house_price.data_loader import CleaningReport, load_dataset, read_csv
from house_price.database import Database, PredictionRepository, PropertyRepository
from house_price.entities import Property, PropertyFeatures
from house_price.exceptions import DataLoadError, ModelNotTrainedError, ValidationError
from house_price.model import HousePriceModel

log = logging.getLogger(__name__)

SEED_LISTINGS = 60


class HousePriceService:
    """High-level operations used by the web app and scripts."""

    def __init__(
        self,
        db: Database,
        model_path: str | Path = MODEL_PATH,
        data_path: str | Path = DATA_PATH,
    ) -> None:
        self.db = db
        self.properties = PropertyRepository(db)
        self.predictions = PredictionRepository(db)
        self.model_path = Path(model_path)
        self.data_path = Path(data_path)
        self._model: HousePriceModel | None = None

    # ------------------------------------------------------------- model
    @property
    def model(self) -> HousePriceModel:
        """The trained model, loaded from disk or trained on first use."""
        if self._model is None:
            try:
                self._model = HousePriceModel.load(self.model_path)
            except ModelNotTrainedError:
                log.info("No saved model found; training a new one")
                self.retrain(include_listings=False)
        assert self._model is not None
        return self._model

    def training_data(self, include_listings: bool = True) -> pd.DataFrame:
        """The base dataset, optionally with listings stored in the database."""
        df, _ = load_dataset(self.data_path)
        if include_listings:
            listings = [p.to_dict() for p in self.properties.all()]
            if listings:
                extra = pd.DataFrame(listings)[FEATURES + [TARGET]]
                df = pd.concat([df, extra], ignore_index=True).drop_duplicates()
        return df

    def retrain(self, include_listings: bool = True) -> dict[str, Any]:
        """Train a fresh model, save it and make it the active model."""
        model = HousePriceModel()
        info = model.train(self.training_data(include_listings))
        model.save(self.model_path)
        self._model = model
        return info

    # --------------------------------------------------------- prediction
    def predict(self, data: dict[str, Any], save: bool = True, note: str = "") -> dict[str, Any]:
        """Validate input, predict a price and optionally store the result."""
        features = PropertyFeatures.from_dict(data)
        result = self.model.predict(features)
        if save:
            return self.predictions.create(features.to_dict(), result, note)
        return {**features.to_dict(), **result}

    def comparable_listings(self, data: dict[str, Any], limit: int = 5) -> list[Property]:
        """Stored listings in the same location with a similar bedroom count."""
        features = PropertyFeatures.from_dict(data)
        listings, _ = self.properties.search(location=features.location, sort="price", limit=200)
        listings.sort(key=lambda p: (abs(p.bedrooms - features.bedrooms), abs(p.size_sqm - features.size_sqm)))
        return listings[:limit]

    def price_check(self, prop: Property) -> dict[str, Any]:
        """Compare a listing's asking price with the model's estimate."""
        estimate = self.model.predict(prop)
        diff = (prop.price - estimate["predicted_price"]) / estimate["predicted_price"]
        if prop.price < estimate["lower_bound"]:
            verdict = "Below market"
        elif prop.price > estimate["upper_bound"]:
            verdict = "Above market"
        else:
            verdict = "Fair price"
        return {**estimate, "difference": diff, "verdict": verdict}

    # ------------------------------------------------------------ import
    def import_listings(self, source: str | Path | IO) -> CleaningReport:
        """Import listings from a CSV file.

        Every row goes through the same validation as the web form. Invalid
        and duplicate rows are skipped and reported, valid rows are saved.
        """
        df = read_csv(source)
        missing = [c for c in FEATURES + [TARGET] if c not in df.columns]
        if missing:
            raise DataLoadError(f"Missing required columns: {', '.join(missing)}")
        report = CleaningReport(rows_read=len(df))
        before = len(df)
        df = df.drop_duplicates()
        report.duplicates_removed = before - len(df)

        props: list[Property] = []
        for idx, row in df.iterrows():
            record = {k: (None if pd.isna(v) else v) for k, v in row.to_dict().items()}
            if not record.get("title"):
                record["title"] = (
                    f"{record.get('bedrooms')}-bed {record.get('property_type')} in {record.get('location')}"
                )
            record.pop("id", None)
            record.pop("created_at", None)
            try:
                props.append(Property.from_dict(record))
            except ValidationError as exc:
                report.invalid_rows.append((int(idx) + 2, str(exc)))
        self.properties.bulk_create(props)
        report.rows_kept = len(props)
        return report

    def seed_if_empty(self, n: int = SEED_LISTINGS) -> int:
        """Fill an empty listings table with sample rows from the dataset."""
        if self.properties.count() > 0:
            return 0
        df, _ = load_dataset(self.data_path)
        sample = df.sample(n=min(n, len(df)), random_state=7)
        props = []
        for _, row in sample.iterrows():
            record = row.to_dict()
            price = record.pop(TARGET)
            title = f"{int(record['bedrooms'])}-bed {record['property_type']} in {record['location']}"
            props.append(Property(title=title, price=price, **record))
        return self.properties.bulk_create(props)
