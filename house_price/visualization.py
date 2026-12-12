"""Static charts (PNG) built with matplotlib and seaborn.

These are used in the project report and can be regenerated with
``python -m scripts.train --charts``. The web dashboard draws interactive
versions of the same charts in the browser.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import matplotlib

matplotlib.use("Agg")  # no display needed (servers, tests)

import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
import seaborn as sns  # noqa: E402
from matplotlib.ticker import FuncFormatter  # noqa: E402

BLUE = "#257de0"
BLUE_LIGHT = "#84b9f3"
INK = "#191919"
INK_SECONDARY = "#666666"
GRID = "#e6e6e6"
LABELS = {
    "size_sqm": "Size (sqm)",
    "location": "Location",
    "year_built": "Year built",
    "bathrooms": "Bathrooms",
    "property_type": "Property type",
    "bedrooms": "Bedrooms",
    "furnished": "Furnished",
    "parking_spaces": "Parking spaces",
    "has_pool": "Swimming pool",
    "has_security": "24h security",
}

millions = FuncFormatter(lambda v, _: f"₦{v / 1e6:,.0f}M")


def _style() -> None:
    sns.set_theme(style="whitegrid")
    plt.rcParams.update(
        {
            "axes.edgecolor": GRID,
            "axes.labelcolor": INK_SECONDARY,
            "axes.titlecolor": INK,
            "axes.titleweight": "bold",
            "axes.titlesize": 13,
            "axes.titlelocation": "left",
            "xtick.color": INK_SECONDARY,
            "ytick.color": INK_SECONDARY,
            "grid.color": GRID,
            "font.size": 10,
        }
    )


def _save(fig: plt.Figure, path: Path) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.tight_layout()
    fig.savefig(path, dpi=150, facecolor="white")
    plt.close(fig)
    return path


def price_by_location(df: pd.DataFrame, path: Path) -> Path:
    """Horizontal bar chart of median price per location."""
    _style()
    data = df.groupby("location")["price"].median().sort_values()
    fig, ax = plt.subplots(figsize=(8, 5.5))
    ax.barh(data.index, data.values, color=BLUE, height=0.7)
    ax.xaxis.set_major_formatter(millions)
    ax.set_title("Median price by location")
    ax.set_xlabel("Median price")
    ax.grid(axis="y", visible=False)
    return _save(fig, path)


def price_distribution(df: pd.DataFrame, path: Path) -> Path:
    """Histogram of prices on a log scale (prices are right-skewed)."""
    _style()
    fig, ax = plt.subplots(figsize=(8, 4.5))
    bins = np.logspace(np.log10(df["price"].min()), np.log10(df["price"].max()), 40)
    ax.hist(df["price"], bins=bins, color=BLUE, edgecolor="white", linewidth=1)
    ax.set_xscale("log")
    ax.xaxis.set_major_formatter(millions)
    ax.set_title("Distribution of property prices (log scale)")
    ax.set_xlabel("Price")
    ax.set_ylabel("Number of properties")
    return _save(fig, path)


def size_vs_price(df: pd.DataFrame, path: Path) -> Path:
    """Scatter of size against price."""
    _style()
    fig, ax = plt.subplots(figsize=(8, 4.5))
    ax.scatter(df["size_sqm"], df["price"], s=14, color=BLUE, alpha=0.45, edgecolors="none")
    ax.set_yscale("log")
    ax.yaxis.set_major_formatter(millions)
    ax.set_title("Property size vs price")
    ax.set_xlabel("Size (sqm)")
    ax.set_ylabel("Price (log scale)")
    return _save(fig, path)


def actual_vs_predicted(actual: list[float], predicted: list[float], path: Path) -> Path:
    """Scatter of actual vs predicted prices on the test set, with the ideal line."""
    _style()
    actual_arr, pred_arr = np.asarray(actual), np.asarray(predicted)
    fig, ax = plt.subplots(figsize=(6.5, 6))
    lo, hi = min(actual_arr.min(), pred_arr.min()), max(actual_arr.max(), pred_arr.max())
    ax.plot([lo, hi], [lo, hi], color=INK_SECONDARY, linewidth=1.5, linestyle="--", label="Perfect prediction")
    ax.scatter(actual_arr, pred_arr, s=16, color=BLUE, alpha=0.55, edgecolors="none", label="Test property")
    ax.set_xscale("log")
    ax.set_yscale("log")
    ax.xaxis.set_major_formatter(millions)
    ax.yaxis.set_major_formatter(millions)
    ax.set_title("Actual vs predicted price (test set)")
    ax.set_xlabel("Actual price")
    ax.set_ylabel("Predicted price")
    ax.legend(frameon=False, loc="upper left")
    return _save(fig, path)


def feature_importance(importances: dict[str, float], path: Path) -> Path:
    """Horizontal bar chart of relative feature importance."""
    _style()
    items = sorted(importances.items(), key=lambda kv: kv[1])
    labels = [LABELS.get(k, k) for k, _ in items]
    values = [v * 100 for _, v in items]
    fig, ax = plt.subplots(figsize=(8, 4.8))
    ax.barh(labels, values, color=BLUE, height=0.7)
    for y, v in enumerate(values):
        if v >= 1:
            ax.text(v + 0.6, y, f"{v:.1f}%", va="center", color=INK, fontsize=9)
    ax.set_title("What drives the price: feature importance")
    ax.set_xlabel("Share of importance (%)")
    ax.grid(axis="y", visible=False)
    return _save(fig, path)


def model_comparison(comparison: dict[str, dict[str, float]], path: Path) -> Path:
    """Bar chart comparing the test R² of each algorithm."""
    _style()
    names = list(comparison)
    r2 = [comparison[n]["r2"] for n in names]
    best = max(range(len(names)), key=lambda i: r2[i])
    colors = [BLUE if i == best else BLUE_LIGHT for i in range(len(names))]
    fig, ax = plt.subplots(figsize=(7, 4))
    bars = ax.bar(names, r2, color=colors, width=0.55)
    for bar, value in zip(bars, r2):
        ax.text(bar.get_x() + bar.get_width() / 2, value + 0.005, f"{value:.3f}", ha="center", color=INK)
    ax.set_ylim(min(r2) - 0.05, 1.0)
    ax.set_title("Model comparison: R² on test set (higher is better)")
    ax.set_ylabel("R² score")
    ax.grid(axis="x", visible=False)
    return _save(fig, path)


def generate_all(df: pd.DataFrame, info: dict[str, Any], out_dir: Path) -> list[Path]:
    """Create every chart in ``out_dir`` and return their paths."""
    out_dir = Path(out_dir)
    return [
        price_by_location(df, out_dir / "price_by_location.png"),
        price_distribution(df, out_dir / "price_distribution.png"),
        size_vs_price(df, out_dir / "size_vs_price.png"),
        actual_vs_predicted(info["test_actual"], info["test_predicted"], out_dir / "actual_vs_predicted.png"),
        feature_importance(info["feature_importances"], out_dir / "feature_importance.png"),
        model_comparison(info["comparison"], out_dir / "model_comparison.png"),
    ]
