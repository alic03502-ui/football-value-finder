import math
import re


def first(data, keys, default=None):

    if not isinstance(data, dict):
        return default

    for key in keys:
        if data.get(key) is not None:
            return data[key]

    return default


def team_names(fixture):

    home = first(fixture, ["homeTeam", "home_team", "home"])
    away = first(fixture, ["awayTeam", "away_team", "away"])

    def name(value):

        if isinstance(value, dict):
            return first(value, ["name", "teamName", "shortName"], "")

        return str(value or "")

    return name(home), name(away)


def fixture_id(fixture):
    return first(fixture, ["id", "fixtureId", "fixture_id", "matchId"])


def numeric(value):

    try:
        if isinstance(value, dict):
            value = first(value, ["total", "score", "value"])

        return float(value)
    except Exception:
        return None


def score(fixture):

    data = first(fixture, ["score", "scores", "result"], {})

    if isinstance(data, dict):

        home = first(data, ["home", "homeScore", "home_score"])
        away = first(data, ["away", "awayScore", "away_score"])

        if isinstance(home, dict):
            home = first(home, ["total", "score"])

        if isinstance(away, dict):
            away = first(away, ["total", "score"])

    else:

        home = first(fixture, ["homeScore", "home_score"])
        away = first(fixture, ["awayScore", "away_score"])

    home = numeric(home)
    away = numeric(away)

    if home is None or away is None:
        return None

    return int(home), int(away)


def norm(value):
    return re.sub(r"[^a-z0-9]", "", str(value).lower())


def poisson_prob(k, lam):

    return (
        math.exp(-lam)
        * (lam ** k)
        / math.factorial(k)
    )


def poisson_distribution(lam, maximum=12):

    values = [
        poisson_prob(i, lam)
        for i in range(maximum + 1)
    ]

    total = sum(values)

    return [x / total for x in values]


def goal_model(home, away, history):

    home_rows = []
    away_rows = []

    for row in history:

        h = norm(row["home"])
        a = norm(row["away"])

        if h == norm(home):

            home_rows.append((
                row["home_goals"],
                row["away_goals"]
            ))

        elif a == norm(home):

            home_rows.append((
                row["away_goals"],
                row["home_goals"]
            ))

        if h == norm(away):

            away_rows.append((
                row["home_goals"],
                row["away_goals"]
            ))

        elif a == norm(away):

            away_rows.append((
                row["away_goals"],
                row["home_goals"]
            ))

    home_rows = home_rows[:12]
    away_rows = away_rows[:12]

    if min(len(home_rows), len(away_rows)) < 5:
        return None

    home_attack = sum(x[0] for x in home_rows) / len(home_rows)
    home_defence = sum(x[1] for x in home_rows) / len(home_rows)

    away_attack = sum(x[0] for x in away_rows) / len(away_rows)
    away_defence = sum(x[1] for x in away_rows) / len(away_rows)

    lam_home = max(
        0.15,
        min(4.0, (home_attack + away_defence) / 2)
    )

    lam_away = max(
        0.15,
        min(4.0, (away_attack + home_defence) / 2)
    )

    hp = poisson_distribution(lam_home)
    ap = poisson_distribution(lam_away)

    outcomes = {
        "home": 0.0,
        "draw": 0.0,
        "away": 0.0,
        "btts_yes": 0.0,
        "over_2_5": 0.0,
        "under_2_5": 0.0
    }

    for h, ph in enumerate(hp):

        for a, pa in enumerate(ap):

            p = ph * pa

            if h > a:
                outcomes["home"] += p
            elif h == a:
                outcomes["draw"] += p
            else:
                outcomes["away"] += p

            if h > 0 and a > 0:
                outcomes["btts_yes"] += p

            if h + a >= 3:
                outcomes["over_2_5"] += p
            else:
                outcomes["under_2_5"] += p

    outcomes["btts_no"] = 1 - outcomes["btts_yes"]
    outcomes["sample"] = min(len(home_rows), len(away_rows))
    outcomes["home_lambda"] = lam_home
    outcomes["away_lambda"] = lam_away

    return outcomes


def historical_values(history, field, team=None):

    values = []

    for row in history:

        if team is None:

            h = row.get("home_" + field)
            a = row.get("away_" + field)

            if h is not None and a is not None:
                values.append(float(h) + float(a))

        else:

            if norm(row["home"]) == norm(team):
                value = row.get("home_" + field)
            elif norm(row["away"]) == norm(team):
                value = row.get("away_" + field)
            else:
                continue

            if value is not None:
                values.append(float(value))

    return values


def empirical_probability(values, line, side):

    values = [
        float(v)
        for v in values
        if v is not None
    ]

    if len(values) < 6:
        return None

    if side == "over":
        wins = sum(v > line for v in values)
    elif side == "under":
        wins = sum(v < line for v in values)
    else:
        return None

    # Exclude pushes from the denominator.
    pushes = sum(v == line for v in values)
    decisive = len(values) - pushes

    if decisive < 6:
        return None

    # Laplace smoothing.
    return (wins + 1) / (decisive + 2)


def confidence_and_units(probability, odds, sample):

    ev = (probability * odds - 1) * 100

    if sample >= 12 and ev >= 10:
        return "High", 2.0

    if sample >= 8 and ev >= 6:
        return "Medium", 1.0

    if sample >= 6 and ev >= 3:
        return "Low", 0.5

    return "No bet", 0.0


def probability_for_market(
    market_key,
    selection,
    point,
    description,
    home,
    away,
    history,
    goals
):

    key = norm(market_key)
    selection_norm = norm(selection)
    description_norm = norm(description)

    # Match result.
    if key in ("h2h", "h2h3way") and goals:

        if selection_norm in ("home", "1"):
            return goals["home"], goals["sample"]

        if selection_norm in ("draw", "x"):
            return goals["draw"], goals["sample"]

        if selection_norm in ("away", "2"):
            return goals["away"], goals["sample"]

    # Double chance.
    if key == "doublechance" and goals:

        if "homeordraw" in selection_norm or selection_norm == "1x":
            return goals["home"] + goals["draw"], goals["sample"]

        if "draworaway" in selection_norm or selection_norm == "x2":
            return goals["draw"] + goals["away"], goals["sample"]

        if "homeoraway" in selection_norm or selection_norm == "12":
            return goals["home"] + goals["away"], goals["sample"]

    # Draw no bet.
    if key == "drawnobet" and goals:

        denominator = goals["home"] + goals["away"]

        if denominator <= 0:
            return None, 0

        if selection_norm == "home":
            return goals["home"] / denominator, goals["sample"]

        if selection_norm == "away":
            return goals["away"] / denominator, goals["sample"]

    # BTTS.
    if "btts" in key and goals:

        if selection_norm == "yes":
            return goals["btts_yes"], goals["sample"]

        if selection_norm == "no":
            return goals["btts_no"], goals["sample"]

    # Identify statistic and time period.
    period = "full"

    if "1sthalf" in key or "firsthalf" in key:
        period = "first"

    elif "2ndhalf" in key or "secondhalf" in key:
        period = "second"

    if "corner" in key:
        stat = "corners"

    elif "card" in key:
        stat = "yellow"

    elif "total" in key or "spread" in key:
        stat = "goals"

    else:
        stat = None

    if stat is None:
        return None, 0

    if point is None:
        return None, 0

    try:
        line = float(point)
    except Exception:
        return None, 0

    side = "over" if selection_norm == "over" else (
        "under" if selection_norm == "under" else None
    )

    if side is None:
        return None, 0

    # Select historical fields.
    if stat == "corners":
        suffix = "" if period == "full" else "_" + period
        field = "corners" if period == "full" else period + "_corners"

    elif stat == "yellow":
        suffix = "" if period == "full" else "_" + period
        field = "yellow" if period == "full" else period + "_yellow"

    else:
        field = "goals" if period == "full" else period + "_goals"

    # Team totals use the team named in the bookmaker outcome description.
    team = None

    if "teamtotal" in key:

        if norm(home) in description_norm:
            team = home
        elif norm(away) in description_norm:
            team = away

        if team is None:
            return None, 0

        values = historical_values(history, field, team)

    else:

        values = historical_values(history, field)

    probability = empirical_probability(values, line, side)

    return probability, len(values)