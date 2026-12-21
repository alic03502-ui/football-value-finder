# Football Value Finder

A Streamlit football odds scanner using GOAL API and The Odds API.

## Features

- Daily football fixtures.
- Historical results and match statistics.
- Bookmaker odds comparison.
- Fair odds and estimated probabilities.
- Expected value ranking.
- Confidence-based unit recommendations.
- SQLite bet tracking.
- Performance monitoring.
- CSV exports.

## Installation

Install dependencies:

pip install -r requirements.txt

Create:

.streamlit/secrets.toml

Add your GOAL API and Odds API credentials.

Run:

streamlit run app.py

## Deployment

1. Upload all project files to GitHub.
2. Connect the repository to Streamlit Community Cloud.
3. Add your API credentials in Streamlit Secrets.
4. Deploy app.py.

## Important

Market availability depends on the odds provider and bookmaker.

The model skips markets when it cannot calculate a probability from
the available historical statistics.

Backtest and validate all markets before using real money.