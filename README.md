# Football Value Finder

A football probability and fair-odds calculator powered by GOAL API.

## Features

- Daily football fixture scanner.
- Historical match results retrieval.
- Historical team statistics.
- Full-time 1X2 probabilities.
- Double chance and draw no bet probabilities.
- Both teams to score.
- Goals over/under probabilities.
- Corners over/under probabilities.
- Yellow-card over/under probabilities.
- Team goals, corners and yellow-card totals.
- First-half and second-half markets when data is available.
- Fair odds calculations.
- Historical sample size and data confidence.
- CSV export.

## No bookmaker integration

This application does not use The Odds API.

It does not retrieve bookmaker odds, compare bookmakers, calculate
expected value, or recommend stake sizes.

The user compares the model's fair odds with bookmaker prices
independently.

## Installation

Install dependencies:

    pip install -r requirements.txt

Create:

    .streamlit/secrets.toml

Add your GOAL API credentials:

    GOAL_API_KEY = "YOUR_GOAL_API_KEY"

    GOAL_API_BASE = "https://api.goal-api.com/v1"

    GOAL_FIXTURES_PATH = "/fixtures/date/{date}"
    GOAL_RESULTS_PATH = "/results"

    GOAL_STATISTICS_PATH = "/fixtures/{id}/statistics?half={half}"
    GOAL_CARDS_PATH = "/fixtures/{id}/cards"

Run locally:

    streamlit run app.py

## Streamlit deployment

1. Push the project files to GitHub.
2. Connect the repository to Streamlit Community Cloud.
3. Add your GOAL API key in Streamlit Secrets.
4. Deploy app.py.

## Fair odds

Fair odds are calculated as:

    Fair odds = 1 / estimated probability

Example:

    Probability = 60%
    Fair odds = 1.67

## Important limitations

The model only displays markets for which it has sufficient historical
observations.

A displayed probability is an estimate, not a guarantee. The model
requires backtesting and calibration before its predictions should
be treated as reliable.