import re
from difflib import SequenceMatcher

from model_engine import (
    team_names,
    fixture_id,
    goal_model,
    probability_for_market,
    confidence_and_units
)


def normalize(value):
    return re.sub(r"[^a-z0-9]", "", str(value).lower())


def match_event(fixture, events):

    home, away = team_names(fixture)

    best_event = None
    best_score = 0

    for event in events:

        score_home = SequenceMatcher(
            None,
            normalize(home),
            normalize(event.get("home_team", ""))
        ).ratio()

        score_away = SequenceMatcher(
            None,
            normalize(away),
            normalize(event.get("away_team", ""))
        ).ratio()

        combined = (score_home + score_away) / 2

        if combined > best_score:
            best_score = combined
            best_event = event

    if best_score >= 0.80:
        return best_event

    return None


def bookmaker_outcomes(event):

    output = []

    for bookmaker in event.get("bookmakers", []):

        for market in bookmaker.get("markets", []):

            market_key = market.get("key", "")

            for outcome in market.get("outcomes", []):

                try:
                    price = float(outcome.get("price"))
                except Exception:
                    continue

                if price <= 1:
                    continue

                output.append({
                    "market_key": market_key,
                    "market_name": market.get("name", market_key),
                    "selection": outcome.get("name", ""),
                    "description": outcome.get("description", ""),
                    "point": outcome.get("point"),
                    "odds": price,
                    "bookmaker": bookmaker.get(
                        "title",
                        bookmaker.get("key", "Unknown")
                    )
                })

    return output


def evaluate_fixture(fixture, event, history, minimum_ev=3):

    home, away = team_names(fixture)

    goals = goal_model(home, away, history)

    candidates = []

    for outcome in bookmaker_outcomes(event):

        probability, sample = probability_for_market(
            market_key=outcome["market_key"],
            selection=outcome["selection"],
            point=outcome["point"],
            description=outcome["description"],
            home=home,
            away=away,
            history=history,
            goals=goals
        )

        if probability is None:
            continue

        if not 0 < probability < 1:
            continue

        ev = (probability * outcome["odds"] - 1) * 100

        if ev < minimum_ev:
            continue

        confidence, units = confidence_and_units(
            probability,
            outcome["odds"],
            sample
        )

        if units == 0:
            continue

        candidates.append({
            "fixture_id": fixture_id(fixture),
            "home": home,
            "away": away,
            "market": outcome["market_name"],
            "market_key": outcome["market_key"],
            "selection": outcome["selection"],
            "description": outcome["description"],
            "line": outcome["point"],
            "odds": outcome["odds"],
            "probability": probability,
            "fair_odds": 1 / probability,
            "ev": ev,
            "bookmaker": outcome["bookmaker"],
            "sample": sample,
            "confidence": confidence,
            "units": units
        })

    # Keep only the best bookmaker price for each selection.
    best = {}

    for candidate in candidates:

        key = (
            candidate["market_key"],
            candidate["selection"],
            candidate["description"],
            candidate["line"]
        )

        if key not in best or candidate["odds"] > best[key]["odds"]:
            best[key] = candidate

    return list(best.values())