# WARP.md

This file provides guidance to WARP (warp.dev) when working with code in this repository.

## Repository overview

Full-stack financial data analysis and ML system for macro indicators, FX, and gold using **Django + DRF + MySQL** for the backend and **Vue 3 + Vite + Element Plus + ECharts** for the frontend.

Top-level layout:
- `DjangoProject/`: Django backend (REST API, data/ML pipeline, scripts)
- `vue/`: Vue 3 SPA frontend (dashboard, data collection, visualization, ML UI)
- Root Python scripts (e.g. `collect_xauusd.py`, `train_direction_*.py`, `ml_demo.py`) for offline data/ML experiments and utilities.

Backend and frontend are developed and run independently but communicate via `/api/...` endpoints, proxied by Vite in development.

---

## Core commands

All commands below assume **PowerShell on Windows**, as in the existing docs.

### Backend (Django + DRF)

**Environment & install**
- Create and activate venv (from `DjangoProject/`):
  - `py -3.13 -m venv .venv`
  - `.\.venv\Scripts\Activate.ps1`
- Install dependencies:
  - `pip install -r requirements.txt`

**Database and server**
- Apply migrations:
  - `python manage.py migrate`
- Create superuser:
  - `python manage.py createsuperuser`
- Run dev server:
  - `python manage.py runserver 8000`
- Convenience script (activates venv, ensures MySQL, migrates, then runs server):
  - `./start_server.ps1`

**Backend API tests** (HTTP-level smoke tests; Django server must already be running):
- Full API test suite:
  - `python test_api.py`
- ML API tests (assumes trained model under `models/`):
  - `python test_ml_api.py`
- Correlation edge-case tests (e.g. `XAUUSD=X` handling):
  - `python test_correlation_fix.py`

**Backend unit tests (pytest + pytest-django)**
- Tests live under `DjangoProject/tests/` and use Django’s test client via pytest-django.
- Typical command from the repo root (or `DjangoProject/`):
  - `cd DjangoProject && pytest`

**Running a single backend test script**
- The existing `test_*.py` scripts are plain Python modules. To run one of them individually, execute the script directly, e.g.:
  - `python test_api.py`

**Django shell / DB ops**
- Open a Django shell for ad-hoc queries or debugging:
  - `python manage.py shell`
- Re-run migrations or create schema changes:
  - `python manage.py makemigrations`
  - `python manage.py migrate`

### Frontend (Vue 3 + Vite)

From the `vue/` directory:

**Install & dev server**
- Install dependencies:
  - `npm install`
- Run dev server (Vite, with proxy to Django at `http://127.0.0.1:8000` for `/api`):
  - `npm run dev`

**Build/preview**
- Production build:
  - `npm run build`
- Preview built assets:
  - `npm run preview`

There is no custom lint/test script defined in `vue/package.json`; only the default Vite scripts are present.

---

## High-level architecture

### Backend: Django project structure

Backend root: `DjangoProject/`

- `DjangoProject/` (inner package)
  - `settings.py`: core configuration (MySQL connection via environment variables, CORS, installed apps). `corsheaders` and `rest_framework` are enabled, and the custom `api` app is registered.
  - `urls.py`: routes `/admin/` to Django admin and `/api/` to the `api` app.
- `api/`
  - `models.py`:
    - **DataSource**: catalog of data sources (yfinance, World Bank, etc.).
    - **Indicator**: metadata for macro/FX/commodity indicators (code, category, frequency, unit).
    - **TimeSeries / TimeSeriesData**: time series metadata and individual data points (OHLCV, indices, etc.), with indexes on symbol and date.
    - **ETLRun**: records data collection/cleaning/feature jobs, including status, log, and parameters.
    - **FeatureSet**: versioned feature set definitions (feature columns + target column).
    - **ModelRun**: model training runs (algorithm, task type, hyperparameters, metrics, model file path).
    - **Prediction**: per-model per-date prediction values plus optional actuals and confidence intervals.
    - **Export**: export jobs and generated files (CSV/JSON/XLSX, etc.).
  - `views.py` (classical API + exports):
    - Health check: `health` → `/api/health/`.
    - ViewSets: `DataSourceViewSet`, `IndicatorViewSet`, `TimeSeriesViewSet`, `ETLRunViewSet` registered under `/api/sources/`, `/api/indicators/`, `/api/series/`, `/api/etl-runs/`.
    - Data collection: `collect_data` → `/api/collect/` (delegates to `run_collection_task` in `collectors.py`, creates `ETLRun`).
    - Time series querying: `get_timeseries` → `/api/timeseries/` (symbol + optional date range; returns metadata + data array).
    - Symbol inventory: `get_available_symbols` → `/api/symbols/` (filters active `TimeSeries`).
    - Correlation: `calculate_correlation` → `/api/metrics/correlation/` (builds aligned `pandas` frame, returns correlation matrix, detailed error handling for missing/empty symbols and `XAUUSD=X`).
    - Data clearing and maintenance: `clear_timeseries_data`, `delete_timeseries_range`, `clear_etl_runs`.
    - Export pipeline:
      - `export_timeseries_data` → `/api/export/timeseries/`: dumps a symbol’s time series to CSV/JSON/XLSX, writes under `exports/` directory and records an `Export` row.
      - `list_exports` → `/api/export/list/`: paginated, filterable export listing.
      - `download_export` → `/api/export/download/`: guarded file download (only from `exports/`).
      - `delete_export` → `/api/export/delete/`: delete export file + DB record if applicable.
  - `ml_views.py` (ML pipeline APIs):
    - Training entrypoint: `train_ml_model` → `/api/ml/train/`.
      - **Direction (classification) branch**: constructs return-based features (lagged returns and moving averages) across multiple symbols using `align_multiple_series`, trains a calibrated logistic regression with custom threshold search and logs metrics.
      - **Regression branch**: uses `build_feature_set` to build feature DataFrame and delegates to `train_model_pipeline` in `ml_models.py`.
      - Persists `ModelRun` records and logs to `logs/training_runs.jsonl` and `logs/training_runs.md`.
    - Prediction: `predict_next_value` → `/api/ml/predict/`.
      - Loads a saved `MLModel` (`MLModel.load_model`), reconstructs latest feature row from aligned series, applies scaler and model, then stores/updates `Prediction` linked to the matching `ModelRun`.
      - Handles both classification (direction signals with probability and decision threshold) and regression cases.
    - Model lifecycle:
      - `list_models` → `/api/ml/models/`: enumerates `.joblib` files under `models/`, optionally introspecting them for metadata.
      - `model_info` → `/api/ml/model-info/`: loads metadata, feature list, and metrics.
      - `feature_importance` → `/api/ml/feature-importance/`: returns model feature importance; if not precomputed, reconstructs features from aligned historical data and computes importance via model coefficients/importance.
      - `delete_model` → `/api/ml/delete-model/`: guarded deletion of model files under `models/`.
  - `collectors.py`, `data_cleaning.py`, `feature_engineering.py` (not fully enumerated here) implement the ETL and feature pipeline used by `views.py` and `ml_views.py`.
  - `serializers.py` defines DRF serializers for all the core models and request payloads (e.g. `CollectionRequestSerializer`, `TimeSeriesQuerySerializer`, `CorrelationRequestSerializer`).

The backend’s main abstractions are:
- **Data source & indicator layer** → `DataSource`, `Indicator`.
- **Time series storage layer** → `TimeSeries`, `TimeSeriesData` with ETL bookkeeping in `ETLRun`.
- **ML orchestration layer** → `FeatureSet`, `ModelRun`, `MLModel` (training pipeline in `ml_models.py`), and `Prediction`.
- **Export/reporting layer** → `Export` plus export endpoints in `views.py`.

### ML training pipeline (`ml_models.py`)

- `MLModel` encapsulates a scikit-learn model (`Ridge`, `Lasso`, `RandomForestRegressor`, optionally `XGBRegressor`) along with a `StandardScaler`, feature names, metrics, and metadata.
- `prepare_data(...)` handles target/feature split, time-ordered train/test split, and scaling.
- `train(...)`, `evaluate(...)`, `cross_validate(...)` implement training and evaluation, including direction-accuracy metric for price-like targets.
- `get_feature_importance(...)` unifies feature importance extraction across tree-based models and linear models.
- `save_model(...)` / `load_model(...)` persist models to `.joblib` with metadata; `load_model` is tolerant of custom/unknown `model_type`.
- `train_model_pipeline(...)` is the main entrypoint used by `ml_views.train_ml_model`: it performs optional hyperparameter search with `TimeSeriesSplit`, trains, evaluates (train/test), optional CV, computes feature importance, and saves the model.
- `compare_models(...)` can be used offline to benchmark multiple model types on the same feature frame.

### Frontend: Vue 3 SPA

Frontend root: `vue/`

- `vite.config.js`:
  - Aliases `@` to `src/`.
  - Configures dev server at port `5173`.
  - Sets proxy so that calls to `/api` are forwarded to `http://127.0.0.1:8000`, allowing the SPA to consume Django APIs without CORS issues.
- `src/main.js`:
  - Creates Vue app from `App.vue`, wires Vue Router and Element Plus, registers all Element Plus icons globally.
- `src/router/index.js`:
  - Defines the main navigation:
    - `/dashboard` – high-level data overview.
    - `/collect` – data collection control panel.
    - `/visualization` – time-series charts (K-line, line, etc.).
    - `/analysis` – correlation analysis.
    - `/models` – ML training/inspection UI.
    - `/export` – data export management.
  - Sets document title from `route.meta.title` and suffixes with `FinLab`.
- `src/utils/request.js`:
  - Configures an Axios instance with `baseURL: '/api'`, JSON headers, 30s timeout, and global response error handling via Element Plus `ElMessage`. All frontend API calls reuse this client.
- `src/api/index.js`:
  - Thin wrappers over backend endpoints for use in components:
    - Health: `checkHealth()` → `/health/`.
    - Data collection: `collectData(...)` → `/collect/` (long timeout for multi-symbol collection).
    - Symbol and time series: `getSymbols()`, `getTimeSeries(...)`, `getSeriesList(...)`, `getSeriesData(id, ...)`.
    - Correlation: `calculateCorrelation(...)` → `/metrics/correlation/`.
    - Maintenance: `clearTimeseriesData(...)`, `clearEtlRuns(...)`, `getETLRuns(...)`.
    - ML: `trainModel(...)`, `getModels()`, `getModelInfo(path)`, `getFeatureImportance(path)`, `predictValue(...)`, `deleteModel(...)`.
    - Export: `exportTimeseries(...)`, `listExports(...)`, `deleteExport(...)`.

The frontend is effectively a thin client over the backend’s domain model: each major page corresponds to a group of backend endpoints and operates on the `TimeSeries`, `ETLRun`, `ModelRun`, `Prediction`, and `Export` abstractions.

### Root scripts and workflows

At the repo root (besides `DjangoProject/` and `vue/`) there are multiple Python scripts such as:
- `collect_more_data.py`, `collect_xauusd.py`, `diagnose_data.py`, `fix_xauusd.py`: utilities for data debugging and ad-hoc collection/repair.
- `ml_demo.py`, `train_direction*.py`, `train_returns.py`, `train_optimized.py`, `tune_final_threshold.py`: various offline ML experiments and training workflows building on the same `api` ETL and `ml_models` pipeline.

These scripts are intended to be run manually (e.g., `python train_direction_final.py`) after the environment is configured and DB/data are in place; they are not integrated into a single CLI entrypoint or test runner.

---

## Notes for future Warp agents

- Prefer using the existing abstractions (`TimeSeries`, `ETLRun`, `ModelRun`, `MLModel`, `FeatureSet`, `Prediction`, `Export`) instead of introducing parallel storage or ad-hoc tables.
- For new backend endpoints, follow the patterns in `api/views.py` and `api/ml_views.py`:
  - Validate requests with DRF serializers.
  - Keep heavy data/ML logic in dedicated modules (`collectors.py`, `feature_engineering.py`, `ml_models.py`) and keep views thin.
- For new frontend pages, add routes under `src/router/index.js` and keep network calls centralized via `src/api/index.js` using the shared Axios instance in `src/utils/request.js`.
- When adding new model types or training modes, extend `MLModel` / `train_model_pipeline` rather than embedding ML logic directly in views.
