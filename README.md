# Local Food Waste Management Dashboard

An interactive data analysis and management dashboard built with **Python**, **SQLite3**, **Pandas**, **Altair**, and **Streamlit** to track food donations, claims, supply-vs-demand gaps, and expiry risk.

## Features

- **Operational Overview:** KPI cards (providers, receivers, total food units, rescued units & rescue rate, claims, completion rate) and interactive Altair charts for provider contributions, claim status distribution, meal/food types, and daily claim trends.
- **City Supply vs. Demand Gap:** Compare donated food supply against completed claims and receiver presence per city to identify surplus hotspots and unclaimed gaps.
- **Filterable Data Explorers:** Browse, filter, search, and export CSVs for `Providers`, `Receivers`, `Food Listings`, and `Claims`.
- **Expiry & Waste Risk Tracker:** Monitor expired and soon-to-expire food listings using `Expiry_Date` to prioritize distribution.
- **Full CRUD & Integrity:** Add food listings, create new claims, update claim statuses (`Pending`, `Completed`, `Cancelled`), register new providers/receivers, and cascade-delete listings with linked claims.
- **SQL Insights:** 13 curated analytical SQL queries with tables, charts, and expandable SQL previews.
- **Automated Testing & CI:** Unit/integration tests in `tests/test_db.py` and GitHub Actions CI in `.github/workflows/ci.yml`.

## Project Structure

```text
Food-Waste-Management-Dashboard/
├── dashboard.py                 # Streamlit UI and navigation
├── db.py                        # SQLite initialization, queries, and CRUD operations
├── DataAnalysisproject1.ipynb   # Exploratory SQL & data analysis notebook
├── requirements.txt             # Python dependencies
├── data/
│   ├── providers.csv
│   ├── receivers.csv
│   ├── food_listings.csv
│   └── claims.csv
├── tests/
│   └── test_db.py               # Database, query, and CRUD unit tests
├── .streamlit/
│   └── config.toml              # Custom Streamlit theme
├── .github/workflows/
│   └── ci.yml                   # Linting, syntax, and test CI pipeline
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
   *(On first run, `food_donation.db` is automatically initialized from the CSV files in `data/`.)*

4. **Run tests**
   ```bash
   python -m unittest discover -s tests -v
   ```
