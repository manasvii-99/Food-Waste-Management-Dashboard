<div align="center">

# 🍴 Local Food Waste Management Dashboard

**Connecting surplus food from local providers with communities in need — powered by Python, SQLite, Pandas, Altair, and Streamlit.**

[![CI](https://github.com/manasvii-99/Food-Waste-Management-Dashboard/actions/workflows/ci.yml/badge.svg)](https://github.com/manasvii-99/Food-Waste-Management-Dashboard/actions/workflows/ci.yml)
![Python](https://img.shields.io/badge/Python-3.11%2B-3776AB?logo=python&logoColor=white)
![Streamlit](https://img.shields.io/badge/Streamlit-1.35%2B-FF4B4B?logo=streamlit&logoColor=white)
![SQLite](https://img.shields.io/badge/SQLite-3-003B57?logo=sqlite&logoColor=white)
![License](https://img.shields.io/badge/License-MIT-2E7D32)

</div>

---

## 🌟 Why This Project?

Food waste and food insecurity often exist side by side in the same cities. This dashboard turns raw donation, receiver, and claim records into **actionable operational insights**—helping organizations spot unclaimed surpluses, prioritize soon-to-expire food, and manage listings & claims in real time.

### 📊 Dataset Snapshot
| Metric | Value |
| :--- | :---: |
| 🏪 **Providers** | `1,000` |
| 🤝 **Receivers** | `1,000` |
| 🍱 **Food Listings** | `1,000` (`25,794` total units) |
| ✅ **Rescued Food Units** | `7,314` (`28.4%` rescue rate) |
| 📦 **Tracked Claims** | `1,000` (`Completed`, `Pending`, `Cancelled`) |

---

## ✨ Key Features

- **📈 Operational Overview:** Live KPI cards (Providers, Receivers, Food Units, Rescued Units & Rate, Claims, Completion Rate) paired with interactive Altair charts for provider contributions, claim status distribution, meal/food breakdowns, and daily claim trends.
- **🏙️ City Supply vs. Demand Gap:** Side-by-side comparison of donated food supply vs. completed claims and receiver presence across cities to highlight underserved areas and surplus hotspots.
- **⏳ Expiry & Waste Risk Tracker:** Flags expired and soon-to-expire food listings using `Expiry_Date` so teams can prioritize distribution before spoilage.
- **🔎 Filterable Data Explorers:** Multi-select filters, live text search, and one-click CSV export across **Providers**, **Receivers**, **Food Listings**, and **Claims**.
- **🛠️ Full CRUD & Data Integrity:** Add food listings, create claims, update claim statuses, register new providers/receivers, and cascade-delete listings with linked claims.
- **🧠 13 Curated SQL Insights:** Pre-built analytical SQL queries with interactive charts, tables, and expandable SQL previews.
- **🧪 Automated Testing & CI:** Unit/integration test suite (`tests/test_db.py`) and GitHub Actions CI (`ruff` + `py_compile` + `pytest`).

---

## 🗂️ Project Structure

```text
Food-Waste-Management-Dashboard/
├── dashboard.py                 # Streamlit UI, charts, filters, and CRUD forms
├── db.py                        # SQLite initialization, queries, and CRUD layer
├── DataAnalysisproject1.ipynb   # Exploratory SQL & data analysis notebook
├── requirements.txt             # Python dependencies
├── pyproject.toml               # Pytest configuration
├── data/
│   ├── providers.csv
│   ├── receivers.csv
│   ├── food_listings.csv
│   └── claims.csv
├── tests/
│   └── test_db.py               # Database, query, and CRUD unit tests
├── .streamlit/
│   └── config.toml              # Custom green sustainability theme
├── .github/workflows/
│   └── ci.yml                   # Automated lint, syntax, and test pipeline
└── .devcontainer/               # GitHub Codespaces / Dev Container setup
```

---

## 🚀 Quick Start

### 1. Clone the repository
```bash
git clone https://github.com/manasvii-99/Food-Waste-Management-Dashboard.git
cd Food-Waste-Management-Dashboard
```

### 2. Install dependencies
```bash
pip install -r requirements.txt
```

### 3. Launch the dashboard
```bash
streamlit run dashboard.py
```
> **Note:** On first launch, `food_donation.db` is automatically created and indexed from the CSV files in `data/`.

---

## 🧪 Running Tests

```bash
python -m pytest -v
# or using standard library unittest:
python -m unittest discover -s tests -v
```

---

## 🛠️ Tech Stack

- **Frontend / App:** [Streamlit](https://streamlit.io/)
- **Visualizations:** [Altair](https://altair-viz.github.io/)
- **Data Processing:** [Pandas](https://pandas.pydata.org/)
- **Database:** [SQLite3](https://www.sqlite.org/)
- **Testing & CI:** `pytest`, `unittest`, `ruff`, GitHub Actions

---

<div align="center">
Made with ❤️ to help reduce local food waste.
</div>
