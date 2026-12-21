import streamlit as st
import pandas as pd

from datetime import date, timedelta

from api_client import GoalAPI
from data_engine import build_history
from model_engine import (
    analyse_fixture,
    team_names,
    fixture_id
)


st.set_page_config(
    page_title="Football Value Finder",
    page_icon="⚽",
    layout="wide"
)


st.title("⚽ Football Value Finder")

st.caption(
    "GOAL API historical analysis · Estimated probabilities · Fair odds"
)


# ---------------------------------------------------------
# SIDEBAR
# ---------------------------------------------------------

with st.sidebar:
    st.header("Scanner settings")

    selected_date = st.date_input(
        "Fixture date",
        value=date.today()
    )

    history_days = st.slider(
        "Historical results window",
        min_value=30,
        max_value=365,
        value=180,
        step=15
    )

    history_matches = st.slider(
        "Historical matches per team",
        min_value=6,
        max_value=15,
        value=10
    )

    maximum_fixtures = st.slider(
        "Maximum fixtures to analyse",
        min_value=10,
        max_value=200,
        value=100,
        step=10
    )

    st.divider()

    st.caption("No bookmaker odds are requested.")
    st.caption("No automatic EV or stake recommendations.")


# ---------------------------------------------------------
# MAIN TABS
# ---------------------------------------------------------

tabs = st.tabs([
    "Daily scanner",
    "Fixture analysis",
    "Market coverage",
    "Methodology"
])


# ---------------------------------------------------------
# SCANNER
# ---------------------------------------------------------

with tabs[0]:

    st.subheader("Daily football scanner")

    st.write(
        "The app retrieves fixtures from GOAL API, loads completed "
        "historical matches, and calculates probabilities only where "
        "the required historical data is available."
    )

    if st.button(
        "SCAN FIXTURES",
        type="primary",
        use_container_width=True
    ):

        try:
            goal_api = GoalAPI()

            with st.spinner("Loading fixtures from GOAL API..."):
                fixtures = goal_api.fixtures(
                    selected_date.isoformat()
                )

            if not fixtures:
                st.warning(
                    "GOAL API returned no fixtures for this date. "
                    "Check the fixture endpoint and selected date."
                )

                st.session_state.pop("last_scan", None)

            else:
                fixtures = fixtures[:maximum_fixtures]

                with st.spinner("Loading historical results..."):
                    start_date = (
                        selected_date - timedelta(days=history_days)
                    ).isoformat()

                    end_date = (
                        selected_date - timedelta(days=1)
                    ).isoformat()

                    historical_results = []
                    offset = 0

                    # Retrieve historical results in batches.
                    for _ in range(15):
                        batch = goal_api.results(
                            start_date,
                            end_date,
                            200,
                            offset
                        )

                        if not batch:
                            break

                        historical_results.extend(batch)

                        if len(batch) < 200:
                            break

                        offset += 200

                all_markets = []
                fixture_reports = []

                history_errors = 0
                analysed_fixtures = 0
                fixtures_without_history = 0

                progress = st.progress(0)

                for index, fixture in enumerate(fixtures):
                    home, away = team_names(fixture)

                    try:
                        history = build_history(
                            goal_api,
                            fixture,
                            historical_results,
                            history_matches
                        )

                        if not history:
                            fixtures_without_history += 1
                        else:
                            analysed_fixtures += 1

                            markets = analyse_fixture(
                                fixture,
                                history
                            )

                            all_markets.extend(markets)

                        fixture_reports.append({
                            "Fixture ID": fixture_id(fixture),
                            "Match": f"{home} vs {away}",
                            "Historical matches": len(history),
                            "Markets calculated": len(
                                markets if history else []
                            ),
                            "Status": (
                                "Analysed"
                                if history
                                else "No usable history"
                            )
                        })

                    except Exception as error:
                        history_errors += 1

                        fixture_reports.append({
                            "Fixture ID": fixture_id(fixture),
                            "Match": f"{home} vs {away}",
                            "Historical matches": 0,
                            "Markets calculated": 0,
                            "Status": f"Error: {str(error)[:100]}"
                        })

                    progress.progress(
                        (index + 1) / len(fixtures)
                    )

                progress.empty()

                results_df = pd.DataFrame(all_markets)

                if not results_df.empty:
                    results_df = results_df.drop_duplicates(
                        subset=[
                            "Match",
                            "Market",
                            "Selection",
                            "Line"
                        ]
                    )

                    results_df = results_df.sort_values(
                        by=["Match", "Market", "Line"],
                        na_position="last"
                    )

                st.session_state["last_scan"] = {
                    "date": selected_date.isoformat(),
                    "fixtures": len(fixtures),
                    "historical_results": len(historical_results),
                    "analysed": analysed_fixtures,
                    "without_history": fixtures_without_history,
                    "errors": history_errors,
                    "markets": results_df,
                    "fixture_reports": pd.DataFrame(fixture_reports)
                }

        except Exception as error:
            st.error(f"Scanner error: {error}")

    scan = st.session_state.get("last_scan")

    if scan:

        st.divider()
        st.subheader("Scan report")

        c1, c2, c3, c4 = st.columns(4)

        c1.metric(
            "Fixtures loaded",
            scan["fixtures"]
        )

        c2.metric(
            "Historical results",
            scan["historical_results"]
        )

        c3.metric(
            "Fixtures analysed",
            scan["analysed"]
        )

        c4.metric(
            "Fixtures without history",
            scan["without_history"]
        )

        st.caption(
            f'Date: {scan["date"]} · '
            f'Fixture errors: {scan["errors"]}'
        )

        markets = scan["markets"]

        st.subheader(
            f"Calculated market outcomes: {len(markets)}"
        )

        if not markets.empty:

            st.dataframe(
                markets,
                use_container_width=True,
                hide_index=True,
                column_config={
                    "Probability": st.column_config.ProgressColumn(
                        "Probability",
                        min_value=0,
                        max_value=1,
                        format="%.1%%"
                    ),
                    "Fair odds": st.column_config.NumberColumn(
                        "Fair odds",
                        format="%.2f"
                    )
                }
            )

            csv = markets.to_csv(index=False)

            st.download_button(
                "Download all fair odds (CSV)",
                csv,
                file_name="football_fair_odds.csv",
                mime="text/csv",
                use_container_width=True
            )

        else:
            st.warning(
                "No markets could be calculated. The historical "
                "statistics may be missing or insufficient."
            )

        with st.expander("Fixture-by-fixture report"):
            st.dataframe(
                scan["fixture_reports"],
                use_container_width=True,
                hide_index=True
            )


# ---------------------------------------------------------
# FIXTURE ANALYSIS
# ---------------------------------------------------------

with tabs[1]:

    st.subheader("Filter calculated outcomes")

    scan = st.session_state.get("last_scan")

    if not scan or scan["markets"].empty:
        st.info("Run the daily scanner first.")
    else:
        markets = scan["markets"].copy()

        match_options = sorted(
            markets["Match"].dropna().unique().tolist()
        )

        selected_match = st.selectbox(
            "Select fixture",
            match_options
        )

        fixture_markets = markets[
            markets["Match"] == selected_match
        ].copy()

        market_options = sorted(
            fixture_markets["Market"].dropna().unique().tolist()
        )

        selected_market = st.selectbox(
            "Select market",
            market_options
        )

        filtered = fixture_markets[
            fixture_markets["Market"] == selected_market
        ].copy()

        st.dataframe(
            filtered,
            use_container_width=True,
            hide_index=True,
            column_config={
                "Probability": st.column_config.ProgressColumn(
                    "Probability",
                    min_value=0,
                    max_value=1,
                    format="%.1%%"
                ),
                "Fair odds": st.column_config.NumberColumn(
                    "Fair odds",
                    format="%.2f"
                )
            }
        )

        st.caption(
            "Fair odds are calculated as 1 divided by the estimated "
            "probability. They are model estimates, not guaranteed prices."
        )


# ---------------------------------------------------------
# MARKET COVERAGE
# ---------------------------------------------------------

with tabs[2]:

    st.subheader("Markets currently calculated")

    st.markdown("""
### Match result
- Full-time home win
- Full-time draw
- Full-time away win
- Double chance: 1X, X2, 12
- Draw no bet: home and away

### Goals
- Both teams to score: yes/no
- Full-time goals totals: 0.5, 1.5, 2.5, 3.5, 4.5
- First-half goals totals, when historical data is available
- Second-half goals totals, when historical data is available
- Home and away team goals totals

### Corners
- Full-time match corners totals
- Home team corners totals
- Away team corners totals
- First-half corners totals, when historical data is available
- Second-half corners totals, when historical data is available

### Yellow cards
- Full-time match yellow-card totals
- Home team yellow-card totals
- Away team yellow-card totals
- First-half yellow-card totals, when historical data is available
- Second-half yellow-card totals, when historical data is available
""")

    st.warning(
        "A market is displayed only when enough historical observations "
        "are available. Missing statistics are not replaced with guesses."
    )


# ---------------------------------------------------------
# METHODOLOGY
# ---------------------------------------------------------

with tabs[3]:

    st.subheader("How the model calculates fair odds")

    st.markdown("""
### 1. Historical data

The model retrieves completed matches from GOAL API and identifies
historical games involving the two teams in each selected fixture.

### 2. Match result probabilities

Full-time result probabilities use a Poisson-style goal model based
on the teams' historical scoring and conceding records.

### 3. Corners and yellow cards

Totals and team totals use historical match observations, with
Laplace smoothing to reduce extreme estimates from small samples.

### 4. Fair odds

The calculation is:

`Fair odds = 1 / estimated probability`

Example:

- Estimated probability: 60%
- Fair odds: 1.67

This is the model's estimated fair price before comparing it with
a bookmaker's offered odds.

### 5. Sample confidence

- Higher sample: 15 or more observations
- Moderate sample: 10–14 observations
- Limited sample: 6–9 observations
- Insufficient data: fewer than 6 observations

Sample size is not proof of predictive accuracy.

### Important

This is a statistical baseline, not a calibrated or independently
validated betting model. Backtesting and probability calibration
are necessary before treating its estimates as reliable.
""")