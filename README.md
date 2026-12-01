# Local Food Waste Management Dashboard

An interactive data analysis and management dashboard built with **Python**, **SQLite3**, **Pandas**, **Altair**, and **Streamlit** to track food donations, claims, provider/receiver activity, and expiry risk.

## Features

- **Operational Overview:** KPI cards (providers, receivers, total food units, claims, completion rate) and interactive Altair charts for provider contributions, claim status distribution, meal/food types, and daily claim trends.
- **Filterable Data Explorers:** Browse, filter, search, and export CSVs for `Providers`, `Receivers`, `Food Listings`, and `Claims`.
- **Expiry & Waste Risk Tracker:** Monitor expired and soon-to-expire food listings using `Expiry_Date` to prioritize distribution.
- **Data Management (CRUD):** Add new food listings, update claim statuses (`Pending`, `Completed`, `Cancelled`), and delete listings directly in SQLite.
- **SQL Insights:** 13 curated analytical SQL queries with tables, charts, and expandable SQL previews.

## Project Structure

```text
Food-Waste-Management-Dashboard/
├── dashboard.py                 # Streamlit dashboard application
├── DataAnalysisproject1.ipynb   # Exploratory SQL & data analysis notebook
├── food_donation.db             # SQLite database (auto-initialized from CSVs if missing)
├── requirements.txt             # Python dependencies
├── data/
│   ├── providers.csv
│   ├── receivers.csv
│   ├── food_listings.csv
│   └── claims.csv
└── .devcontainer/               # Dev container configuration
```

## Getting Started

1. **Clone the repository**
   ```bash
   git clone https://github.com/manasvii-99/Food-Waste-Management-Dashboard.git
   cd Food-Waste-Management-Dashboard
   ```

2. **Install dependencies**
   ```bash
   pip install -r requirements.txt
   ```

3. **Run the dashboard**
   ```bash
   streamlit run dashboard.py
   ```
