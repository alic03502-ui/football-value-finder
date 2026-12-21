import streamlit as st
import pandas as pd

from datetime import date, timedelta

from api_client import GoalAPI, OddsAPI
from data_engine import build_history
from odds_engine import match_event, evaluate_fixture
import storage


st.set_page_config(
    page_title="Football Value Finder",
    page_icon="⚽",
    layout="wide"
)

st.title("⚽ Football Value Finder")
st.caption(
    "Football odds scanner · historical statistics · "
    "probability estimates · value rankings"
)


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

    minimum_ev = st.slider(
        "Minimum estimated value (%)",
        min_value=0.0,
        max_value=20.0,
        value=5.0,
        step=0.5
    )

    maximum_fixtures = st.slider(
        "Maximum fixtures to analyse",
        min_value=10,
        max_value=200,
        value=100,
        step=10
    )

    maximum_recommendations = st.slider(
        "Maximum recommendations",
        min_value=1,
        max_value=50,
        value=15
    )

    odds_regions = st.text_input(
        "Bookmaker regions",
        value="uk,eu"
    )

    st.divider()

    st.caption("High confidence: 2 units")
    st.caption("Medium confidence: 1 unit")
    st.caption("Low confidence: 0.5 units")
    st.caption("No qualifying value: no bet")


tabs = st.tabs([
    "Daily scanner",
    "Recommendations",
    "Bet tracker",
    "Performance",
    "Settings and market coverage"
])


# ---------------------------------------------------------
# MARKET REQUESTS
# ---------------------------------------------------------

MARKET_GROUPS = [
    [
        "h2h",
        "h2h_3_way",
        "double_chance",
        "draw_no_bet",
        "spreads",
        "alternate_spreads"
    ],
    [
        "totals",
        "alternate_totals",
        "team_totals",
        "btts"
    ],
    [
        "totals_corners",
        "alternate_totals_corners",
        "team_totals_corners"
    ],
    [
        "totals_cards",
        "alternate_totals_cards",
        "team_totals_cards"
    ],
    [
        "h2h_1st_half",
        "h2h_2nd_half",
        "totals_1st_half",
        "totals_2nd_half",
        "btts_1st_half",
        "btts_2nd_half"
    ],
    [
        "totals_corners_1st_half",
        "totals_corners_2nd_half",
        "totals_cards_1st_half",
        "totals_cards_2nd_half"
    ]
]


def merge_events(events):

    merged = {}

    for event in events:

        event_id = event.get("id")

        if not event_id:
            event_id = (
                event.get("home_team"),
                event.get("away_team"),
                event.get("commence_time")
            )

        if event_id not in merged:
            merged[event_id] = dict(event)
            merged[event_id]["bookmakers"] = []
            merged[event_id]["_bookmaker_map"] = {}

        target = merged[event_id]

        for bookmaker in event.get("bookmakers", []):

            bookmaker_key = bookmaker.get(
                "key",
                bookmaker.get("title", "unknown")
            )

            if bookmaker_key not in target["_bookmaker_map"]:

                copied = dict(bookmaker)
                copied["markets"] = []

                target["_bookmaker_map"][bookmaker_key] = copied
                target["bookmakers"].append(copied)

            target_book = target["_bookmaker_map"][bookmaker_key]

            existing_markets = {
                market.get("key")
                for market in target_book["markets"]
            }

            for market in bookmaker.get("markets", []):

                if market.get("key") not in existing_markets:
                    target_book["markets"].append(market)

    output = []

    for event in merged.values():
        event.pop("_bookmaker_map", None)
        output.append(event)

    return output


def download_odds(odds_api, regions):

    sports = odds_api.sports()

    soccer = [
        sport
        for sport in sports
        if sport.get("group", "").lower() == "soccer"
        and sport.get("active", True)
        and not sport.get("has_outrights", False)
    ]

    all_events = []
    errors = []

    progress = st.progress(0)

    total = max(1, len(soccer) * len(MARKET_GROUPS))
    completed = 0

    for sport in soccer:

        for group in MARKET_GROUPS:

            try:

                result = odds_api.odds(
                    sport["key"],
                    group,
                    regions
                )

                all_events.extend(result)

            except Exception as error:

                errors.append(
                    f'{sport.get("title", sport["key"])}: {error}'
                )

            completed += 1
            progress.progress(min(1.0, completed / total))

    progress.empty()

    return merge_events(all_events), soccer, errors


# ---------------------------------------------------------
# DAILY SCANNER
# ---------------------------------------------------------

with tabs[0]:

    st.subheader("Daily football value scanner")

    st.write(
        "The scanner checks the fixture list, retrieves bookmaker "
        "prices and analyses historical data. Unsupported markets "
        "are skipped rather than assigned invented probabilities."
    )

    if st.button(
        "SCAN FOOTBALL",
        type="primary",
        use_container_width=True
    ):

        try:

            goal_api = GoalAPI()
            odds_api = OddsAPI()

            with st.spinner("Loading today's fixtures..."):

                fixtures = goal_api.fixtures(
                    selected_date.isoformat()
                )

            if not fixtures:

                st.warning(
                    "The GOAL API returned no fixtures for this date. "
                    "Check the fixture endpoint and date format."
                )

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

                    for _ in range(10):

                        batch = goal_api.results(
                            start_date,
                            end_date,
                            200,
                            offset
                        )

                        historical_results.extend(batch)

                        if len(batch) < 200:
                            break

                        offset += 200

                with st.spinner(
                    "Downloading available bookmaker markets..."
                ):

                    odds_events, competitions, odds_errors = download_odds(
                        odds_api,
                        odds_regions
                    )

                recommendations = []
                matched_fixtures = 0
                analysed_fixtures = 0
                history_errors = 0

                progress = st.progress(0)

                for index, fixture in enumerate(fixtures):

                    event = match_event(
                        fixture,
                        odds_events
                    )

                    if event is None:
                        progress.progress(
                            (index + 1) / len(fixtures)
                        )
                        continue

                    matched_fixtures += 1

                    try:

                        history = build_history(
                            goal_api,
                            fixture,
                            historical_results,
                            history_matches
                        )

                        analysed_fixtures += 1

                        candidates = evaluate_fixture(
                            fixture,
                            event,
                            history,
                            minimum_ev
                        )

                        recommendations.extend(candidates)

                    except Exception:
                        history_errors += 1

                    progress.progress(
                        (index + 1) / len(fixtures)
                    )

                progress.empty()

                # Remove duplicate selections across bookmaker feeds.
                best = {}

                for item in recommendations:

                    key = (
                        item["fixture_id"],
                        item["market_key"],
                        item["selection"],
                        item["description"],
                        item["line"]
                    )

                    if (
                        key not in best
                        or item["odds"] > best[key]["odds"]
                    ):
                        best[key] = item

                recommendations = sorted(
                    best.values(),
                    key=lambda x: x["ev"],
                    reverse=True
                )[:maximum_recommendations]

                if recommendations:

                    storage.save_recommendations(
                        recommendations,
                        selected_date.isoformat()
                    )

                st.session_state["last_scan"] = {
                    "fixtures": len(fixtures),
                    "history": len(historical_results),
                    "events": len(odds_events),
                    "competitions": len(competitions),
                    "matched": matched_fixtures,
                    "analysed": analysed_fixtures,
                    "history_errors": history_errors,
                    "recommendations": recommendations,
                    "odds_errors": odds_errors
                }

        except Exception as error:

            st.error(f"Scanner error: {error}")

    scan = st.session_state.get("last_scan")

    if scan:

        st.divider()

        st.subheader("Scan report")

        c1, c2, c3, c4 = st.columns(4)

        c1.metric(
            "Fixtures",
            scan["fixtures"]
        )

        c2.metric(
            "Odds events",
            scan["events"]
        )

        c3.metric(
            "Matched fixtures",
            scan["matched"]
        )

        c4.metric(
            "Analysed fixtures",
            scan["analysed"]
        )

        st.caption(
            f'Historical results loaded: {scan["history"]} · '
            f'Competitions returned by odds provider: '
            f'{scan["competitions"]} · '
            f'Fixtures with history errors: {scan["history_errors"]}'
        )

        st.subheader(
            f'Value recommendations: {len(scan["recommendations"])}'
        )

        if scan["recommendations"]:

            display = []

            for item in scan["recommendations"]:

                display.append({
                    "Match": (
                        f'{item["home"]} vs {item["away"]}'
                    ),
                    "Market": item["market"],
                    "Selection": item["selection"],
                    "Line": item["line"],
                    "Odds": round(item["odds"], 2),
                    "Probability": (
                        f'{item["probability"]:.1%}'
                    ),
                    "Fair odds": round(item["fair_odds"], 2),
                    "Estimated EV": (
                        f'{item["ev"]:.1f}%'
                    ),
                    "Sample": item["sample"],
                    "Bookmaker": item["bookmaker"],
                    "Confidence": item["confidence"],
                    "Units": item["units"]
                })

            dataframe = pd.DataFrame(display)

            st.dataframe(
                dataframe,
                use_container_width=True,
                hide_index=True
            )

            st.download_button(
                "Download recommendations CSV",
                dataframe.to_csv(index=False),
                file_name="football_value_recommendations.csv",
                mime="text/csv"
            )

        else:

            st.info(
                "No qualifying recommendations. "
                "No bet is better than forcing a selection."
            )

        if scan["odds_errors"]:

            with st.expander("Some odds requests were unavailable"):

                for error in scan["odds_errors"][:20]:
                    st.write(error)


# ---------------------------------------------------------
# RECOMMENDATIONS
# ---------------------------------------------------------

with tabs[1]:

    st.subheader("Saved recommendations")

    saved = storage.get_all()

    if saved:

        pending = [
            item for item in saved
            if item["status"] == "PENDING"
        ]

        st.metric(
            "Pending recommendations",
            len(pending)
        )

        dataframe = pd.DataFrame(saved)

        st.dataframe(
            dataframe,
            use_container_width=True,
            hide_index=True
        )

        st.download_button(
            "Download all recommendations",
            dataframe.to_csv(index=False),
            file_name="all_football_recommendations.csv",
            mime="text/csv"
        )

    else:

        st.info("No saved recommendations yet.")


# ---------------------------------------------------------
# BET TRACKER
# ---------------------------------------------------------

with tabs[2]:

    st.subheader("Settle your bets")

    saved = storage.get_all()

    pending = [
        item for item in saved
        if item["status"] == "PENDING"
    ]

    if not pending:

        st.info("There are no pending bets.")

    else:

        choices = {
            (
                f'#{item["id"]} '
                f'{item["home"]} vs {item["away"]} · '
                f'{item["market"]} · '
                f'{item["selection"]}'
            ): item["id"]
            for item in pending
        }

        selected_bet = st.selectbox(
            "Select bet",
            list(choices.keys())
        )

        settlement = st.selectbox(
            "Result",
            ["WIN", "LOSS", "VOID"]
        )

        if st.button("Save result"):

            storage.settle_bet(
                choices[selected_bet],
                settlement
            )

            st.success("Settlement saved.")
            st.rerun()


# ---------------------------------------------------------
# PERFORMANCE
# ---------------------------------------------------------

with tabs[3]:

    st.subheader("Model performance")

    performance = storage.get_performance()

    a, b, c, d = st.columns(4)

    a.metric(
        "Settled bets",
        performance["settled"]
    )

    b.metric(
        "Win rate",
        f'{performance["win_rate"]:.1%}'
    )

    c.metric(
        "Profit",
        f'{performance["profit"]:+.2f} units'
    )

    d.metric(
        "ROI",
        f'{performance["roi"]:.1%}'
    )

    st.caption(
        "Performance uses manually settled bets. "
        "Void bets are excluded from staked units."
    )


# ---------------------------------------------------------
# SETTINGS AND COVERAGE
# ---------------------------------------------------------

with tabs[4]:

    st.subheader("Market coverage")

    st.markdown("""
### Markets requested from the odds provider

- Match result: 1X2 and three-way result.
- Double chance.
- Draw no bet.
- Match handicaps.
- Match goals totals and alternate totals.
- Team goals totals.
- Both teams to score.
- First-half and second-half results and totals.
- First-half and second-half BTTS.
- Match corners and alternate corner totals.
- Team corners.
- First-half and second-half corner totals.
- Match cards and alternate card totals.
- Team cards.
- First-half and second-half card totals.

### Important model limitations

The application only recommends markets for which it can calculate a probability from the historical data it successfully retrieves.

The current probability engine includes:
- Full-time 1X2.
- Full-time BTTS.
- Full-time goals over/under 2.5.
- Empirical full-time corners totals.
- Empirical full-time team corners totals.
- Empirical full-time yellow-card totals.
- Empirical full-time team yellow-card totals.
- Empirical first-half and second-half totals when the API returns those statistics.

Some markets requested above are not yet modelled. These include Asian and European handicaps, first/second-half 1X2 and first/second-half BTTS. They are skipped rather than assigned a guessed probability.

The quality of corners and card predictions depends on whether the GOAL API returns the relevant statistics in a format the parser recognizes. Check the first scan results before relying on them.

### Confidence and units

- High: at least 12 historical observations and estimated EV of at least 10% — 2 units.
- Medium: at least 8 observations and estimated EV of at least 6% — 1 unit.
- Low: at least 6 observations and estimated EV of at least 3% — 0.5 units.
- Otherwise: no recommendation.

These are screening thresholds, not proof that the probabilities are calibrated or profitable.
    """)

    st.warning(
        "This is a research baseline. Backtest and validate every market "
        "before risking real money. Estimated positive EV is not a guarantee."
    )    
