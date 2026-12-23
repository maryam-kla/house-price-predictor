# User Guide

This guide explains how to use the House Price Prediction System. No programming knowledge is needed to use the web interface.

## Contents

1. [Opening the application](#1-opening-the-application)
2. [Predicting a price](#2-predicting-a-price)
3. [Managing listings](#3-managing-listings)
4. [Checking whether a price is fair](#4-checking-whether-a-price-is-fair)
5. [Prediction history](#5-prediction-history)
6. [Importing and exporting files](#6-importing-and-exporting-files)
7. [The dashboard](#7-the-dashboard)
8. [Retraining the model](#8-retraining-the-model)
9. [Input rules](#9-input-rules)
10. [Troubleshooting](#10-troubleshooting)

---

## 1. Opening the application

- **Online:** open the live link given in the README.
- **On your own computer:** follow the installation steps in the README, run `python run.py` and open <http://127.0.0.1:5000>.

The menu at the top has five pages: **Valuation**, **Listings**, **History**, **Dashboard** and **About**. On a phone, tap the ☰ button to open the menu.

## 2. Predicting a price

1. Go to **Valuation** (the home page).
2. Choose the **Location** and **Property type**.
3. Enter the number of **Bedrooms** and **Bathrooms**, the **Size** in square metres, the **Year built** and the number of **Parking spaces**.
4. Select **Furnished**, **Swimming pool** or **24h security** if they apply.
5. Optionally type a **Note** (for example the client's name) to help you find the prediction later.
6. Review the live property summary. The architectural illustration responds to property type and amenities. It is not a scale drawing. Use the expand button to see a larger view.
7. Click **Predict price**. On a phone, the estimate scrolls into view. If you change the inputs, submit again to refresh the estimate.

The result card shows:

- **Estimated price:** the model's best estimate in Naira.
- **Likely range:** during testing, about 80% of test prices fell inside this range.
- **Price per sqm** and the **model** that made the prediction.
- **Similar listings** in the same location, so you can compare.

Each prediction is saved automatically to the **History** page.

If something is wrong with your input, the form is shown again with the problem fields outlined in red and a message under each one.

## 3. Managing listings

The **Listings** page shows all properties stored in the database.

| Task | How |
| --- | --- |
| **Search** | Type part of a title or location in *Search* and click **Apply**. |
| **Filter** | Choose a *Location*, *Type* or *Min. beds* and click **Apply**. |
| **Sort** | Choose *Sort by* (Newest, Price, Size, Bedrooms, Location) and *Ascending/Descending*. |
| **Clear filters** | Click **Clear**. |
| **Add a listing** | Click **Add listing**, fill in the title, asking price and features, then **Save listing**. |
| **View a listing** | Click its title. |
| **Edit a listing** | Open it and click **Edit**, change the fields, then **Save changes**. |
| **Delete a listing** | Open it, click **Delete** and confirm. This cannot be undone. |

Use the page numbers at the bottom to move between pages (15 listings per page).

## 4. Checking whether a price is fair

Open any listing. The **Price check** card compares the asking price with the model's estimate:

- **Below market** (green): the asking price is lower than the likely range. It may be a bargain, or something about the property is not captured by the data.
- **Fair price** (blue): the asking price is inside the likely range.
- **Above market** (amber): the asking price is higher than the likely range.

The card also shows the percentage difference between the asking price and the estimate.

## 5. Prediction history

The **History** page lists every saved prediction, newest first.

- **Edit a note:** change the text in the *Note* box and click ✓.
- **Delete one prediction:** click the bin icon and confirm.
- **Delete all predictions:** click **Clear all** and confirm.
- **Download:** click **CSV** or **JSON**.

## 6. Importing and exporting files

### Exporting

- On **Listings**, click **CSV** or **JSON** to download every listing.
- On **History**, click **CSV** or **JSON** to download every prediction.

File names include the date and time, for example `properties_20261201_143000.csv`. CSV files open in Excel or Google Sheets.

### Importing listings from CSV

1. On **Listings**, click **Import CSV**.
2. Choose a `.csv` file (maximum 5 MB) and click **Import**.

The first row must contain these column names:

```
title, location, property_type, bedrooms, bathrooms, size_sqm, year_built,
parking_spaces, furnished, has_pool, has_security, price
```

- `title` may be left empty; a title such as "3-bed Flat in Yaba" is created.
- `furnished`, `has_pool` and `has_security` accept 1/0, yes/no or true/false.
- `price` is in Naira, without the ₦ sign (commas are allowed).

Every row is checked with the same rules as the listing form. Valid rows are saved; duplicate and invalid rows are skipped. The **Import report** lists each skipped row with its line number and the reason, so you can fix the file and import those rows again.

**Tip:** export the current listings first and use that file as a template.

## 7. The dashboard

The **Dashboard** summarises the market and the model:

- **Model accuracy (R²):** how much of the variation in prices the model explains (1.0 is perfect).
- **Average error (MAPE):** the average percentage difference between predicted and actual prices on the test set.
- **Listings in database** and the **selected algorithm**.

Charts (hover over a bar or point to see exact values):

- **Median price by location**
- **What drives the price:** the share of influence each feature has on the prediction.
- **Median price by property type**
- **Model comparison:** the accuracy of each algorithm that was tested.
- **Actual vs predicted:** each dot is a test property; dots close to the dashed line were predicted accurately.

Two tables show each algorithm's scores and listing statistics by location.

## 8. Retraining the model

On the **Dashboard**, click **Retrain model**. The system trains all three algorithms again using the original dataset **plus all listings in the database**, picks the best one and starts using it immediately. This takes around 15 seconds. Retrain after importing or adding many listings so the model learns from them.

## 9. Input rules

| Field | Rule |
| --- | --- |
| Location | One of the 15 supported Lagos areas |
| Property type | Flat, Terrace, Semi-Detached Duplex, Detached Duplex, Bungalow or Penthouse |
| Bedrooms | Whole number from 1 to 10 |
| Bathrooms | Whole number from 1 to 12, and no more than bedrooms + 3 |
| Size (sqm) | 20 to 5,000, and at least 10 sqm per bedroom |
| Year built | 1900 to next year (off-plan properties allowed) |
| Parking spaces | Whole number from 0 to 20 (empty means 0) |
| Title (listings) | Required, up to 120 characters |
| Asking price (listings) | ₦100,000 to ₦100 billion |
| Note (predictions) | Optional, up to 200 characters |

## 10. Troubleshooting

| Problem | Solution |
| --- | --- |
| "Your session expired or the form was invalid" | The page was open too long or cookies are blocked. Reload the page and submit again. |
| "Only .csv files are accepted" | Save the spreadsheet as *CSV (Comma delimited)* before importing. |
| "Missing required columns" when importing | Check the header row spelling against section 6. |
| Charts do not appear on the dashboard | Reload the page. If the problem continues, check that JavaScript is enabled. |
| The app is slow the first time it opens online | Free hosting puts the app to sleep when unused; the first request wakes it up (up to a minute). |
| Listings I added online have disappeared | Free hosting resets the database when the service restarts. Export your listings to CSV to keep a copy. |
