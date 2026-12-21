
import streamlit as st
import pandas as pd
from datetime import date

from api_client import (
    GoalAPI, OddsAPI,
    normalize_fixtures, normalize_fixture
)

from value_engine import calculate_value
from storage import (
    initialize, save_bet, get_bets, settle_bet
)

st.set_page_config(
    page_title="Football Value Finder",
    page_icon="⚽",
    layout="wide"
)

initialize()

st.title("⚽ Football Value Finder")
st.caption("Football betting value analysis")

with st.sidebar:
    st.header("Configuration")

    goal_key = st.text_input(
        "GOAL API key",
        value=st.secrets.get("GOAL_API_KEY", ""),
        type="password"
    )

    odds_key = st.text_input(
        "The Odds API key",
        value=st.secrets.get("THE_ODDS_API_KEY", ""),
        type="password"
    )

    bankroll = st.number_input(
        "Bankroll",
        min_value=1.0,
        value=447.0
    )

    minimum_ev = st.slider(
        "Minimum EV %",
        0, 30, 3
    )

    kelly = st.slider(
        "Kelly fraction",
        0.05, 0.50, 0.25
    )

tabs = st.tabs([
    "Fixtures",
    "Odds scanner",
    "Manual odds",
    "Bet tracker",
    "Settings"
])

if "fixtures" not in st.session_state:
    st.session_state.fixtures = []

if "manual_odds" not in st.session_state:
    st.session_state.manual_odds = []

# FIXTURES
with tabs[0]:
    st.subheader("Worldwide fixtures")

    match_date = st.date_input(
        "Select date",
        value=date.today()
    )

    if st.button("Load fixtures", type="primary"):
        if not goal_key:
            st.error("Enter your GOAL API key.")
        else:
            try:
                api = GoalAPI(goal_key)

                raw = api.fixtures(match_date.isoformat())

                st.session_state.fixtures = [
                    normalize_fixture(x)
                    for x in normalize_fixtures(raw)
                ]

                st.success(
                    f"Loaded {len(st.session_state.fixtures)} fixtures."
                )

            except Exception as e:
                st.error(f"Fixture error: {e}")

    fixtures = st.session_state.fixtures

    if fixtures:
        df = pd.DataFrame([
            {
                "League": x["league"],
                "Home": x["home"],
                "Away": x["away"],
                "Kickoff": x["kickoff"],
                "Status": x["status"]
            }
            for x in fixtures
        ])

        st.dataframe(
            df,
            use_container_width=True,
            hide_index=True
        )

        labels = [
            f'{x["home"]} vs {x["away"]} | {x["league"]}'
            for x in fixtures
        ]

        choice = st.selectbox("Choose a match", labels)

        index = labels.index(choice)

        st.session_state.selected_fixture = fixtures[index]

# ODDS SCANNER
with tabs[1]:
    st.subheader("Automatic odds")

    if not odds_key:
        st.info("Enter The Odds API key to retrieve automatic odds.")
    else:
        if st.button("Discover available soccer competitions"):
            try:
                api = OddsAPI(odds_key)
                sports = api.soccer_sports()

                st.session_state.sports = sports

                st.success(
                    f"Found {len(sports)} active soccer competitions."
                )

            except Exception as e:
                st.error(str(e))

        sports = st.session_state.get("sports", [])

        if sports:
            labels = {
                x["title"]: x["key"]
                for x in sports
            }

            selected_sport = st.selectbox(
                "Competition",
                list(labels.keys())
            )

            if st.button("Retrieve bookmaker odds"):
                try:
                    api = OddsAPI(odds_key)

                    data = api.odds(
                        labels[selected_sport]
                    )

                    st.session_state.auto_odds = data

                    st.success(
                        f"Received odds for {len(data)} events."
                    )

                except Exception as e:
                    st.error(str(e))

        auto_odds = st.session_state.get("auto_odds", [])

        if auto_odds:
            rows = []

            for event in auto_odds:
                for bookmaker in event.get("bookmakers", []):
                    for market in bookmaker.get("markets", []):
                        for outcome in market.get("outcomes", []):
                            rows.append({
                                "Home": event.get("home_team"),
                                "Away": event.get("away_team"),
                                "Bookmaker": bookmaker.get("title"),
                                "Market": market.get("key"),
                                "Selection": outcome.get("name"),
                                "Line": outcome.get("point"),
                                "Odds": outcome.get("price")
                            })

            st.dataframe(
                pd.DataFrame(rows),
                use_container_width=True,
                hide_index=True
            )

# MANUAL ODDS
with tabs[2]:
    st.subheader("Manual bookmaker odds")

    fixtures = st.session_state.fixtures

    if fixtures:
        labels = [
            f'{x["home"]} vs {x["away"]}'
            for x in fixtures
        ]

        selected = st.selectbox(
            "Match",
            labels,
            key="manual_fixture"
        )

        fixture = fixtures[labels.index(selected)]

        market = st.selectbox(
            "Market",
            [
                "1X2",
                "Double Chance",
                "Draw No Bet",
                "Over/Under Goals",
                "BTTS",
                "Asian Handicap",
                "European Handicap",
                "Team Goals",
                "Total Corners",
                "Team Corners",
                "Corner Handicap",
                "Total Yellow Cards",
                "Team Yellow Cards",
                "Card Handicap",
                "First Half Goals",
                "First Half Corners",
                "First Half Yellow Cards",
                "Second Half Goals",
                "Second Half Corners",
                "Second Half Yellow Cards"
            ]
        )

        selection = st.text_input(
            "Selection",
            placeholder="Example: Over 2.5"
        )

        odds = st.number_input(
            "Decimal odds",
            min_value=1.01,
            value=1.90,
            step=0.01
        )

        if st.button("Save manual odds"):
            st.session_state.manual_odds.append({
                "fixture": fixture,
                "market": market,
                "selection": selection,
                "odds": odds
            })

            st.success("Odds saved for this session.")

        if st.session_state.manual_odds:
            st.dataframe(
                pd.DataFrame([
                    {
                        "Match": x["fixture"]["home"] + " vs " + x["fixture"]["away"],
                        "Market": x["market"],
                        "Selection": x["selection"],
                        "Odds": x["odds"]
                    }
                    for x in st.session_state.manual_odds
                ]),
                use_container_width=True
            )
    else:
        st.info("Load fixtures first.")

# TRACKER
with tabs[3]:
    st.subheader("Bet history")

    bets = get_bets()

    if bets:
        df = pd.DataFrame(bets)

        st.dataframe(
            df,
            use_container_width=True,
            hide_index=True
        )

        settled = df[df["result"] != "PENDING"]

        if not settled.empty:
            profit = settled["profit"].sum()
            total_stake = settled["stake"].sum()

            c1, c2, c3 = st.columns(3)

            c1.metric("Settled bets", len(settled))
            c2.metric("Net profit", round(profit, 2))
            c3.metric(
                "ROI",
                f"{100 * profit / max(total_stake, 0.01):.2f}%"
            )

        pending = df[df["result"] == "PENDING"]

        if not pending.empty:
            bet_id = st.selectbox(
                "Select bet to settle",
                pending["id"].tolist()
            )

            result = st.selectbox(
                "Result",
                ["WON", "LOST", "VOID"]
            )

            if st.button("Settle bet"):
                settle_bet(int(bet_id), result)
                st.rerun()

    else:
        st.info("No bets recorded yet.")

# SETTINGS
with tabs[4]:
    st.subheader("Model information")

    st.markdown("""
    ### Value calculation

    Expected Value:

    `EV = (Probability × Decimal Odds) - 1`

    Fair Odds:

    `Fair Odds = 1 / Probability`

    ### Risk controls

    - Fractional Kelly staking.
    - Maximum 2% bankroll per selection.
    - Minimum EV filter.
    - Missing data must not produce invented predictions.
    - Record all selections and outcomes.

    ### Development status

    This is the initial application foundation.

    Probability models for all markets, historical
    feature extraction, bookmaker margin removal,
    closing-line tracking and automated settlement
    require further implementation and testing.
    """)
