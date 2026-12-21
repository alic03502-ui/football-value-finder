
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
    home = first(
        fixture,
        ["homeTeam", "home_team", "home", "localteam"]
    )
    away = first(
        fixture,
        ["awayTeam", "away_team", "away", "visitorteam"]
    )

    def name(value):
        if isinstance(value, dict):
            return first(
                value,
                ["name", "teamName", "shortName", "displayName"],
                ""
            ) or ""

        return str(value or "")

    return name(home), name(away)


def fixture_id(fixture):
    return first(
        fixture,
        ["id", "fixtureId", "fixture_id", "matchId", "match_id"]
    )


def numeric(value):
    try:
        if isinstance(value, dict):
            value = first(
                value,
                ["total", "score", "value", "goals"]
            )

        if value is None or value == "":
            return None

        return float(str(value).replace(",", "."))
    except (TypeError, ValueError):
        return None


def score(fixture):
    """
    GOAL API normally returns homeScore and awayScore directly
    on the fixture object.

    Older code only checked a nested score object. If that object
    was missing, it never checked the direct score fields.
    """

    if not isinstance(fixture, dict):
        return None

    # First check the direct GOAL API fields.
    home = first(
        fixture,
        [
            "homeScore",
            "homeTeamScore",
            "home_score",
            "home_team_score",
            "goalsHome",
            "goals_home"
        ]
    )

    away = first(
        fixture,
        [
            "awayScore",
            "awayTeamScore",
            "away_score",
            "away_team_score",
            "goalsAway",
            "goals_away"
        ]
    )

    # Then check nested score/result formats if necessary.
    if home is None or away is None:
        data = first(
            fixture,
            ["score", "scores", "result", "fullTimeScore"],
            {}
        )

        if isinstance(data, dict):
            if home is None:
                home = first(
                    data,
                    [
                        "home",
                        "homeScore",
                        "home_score",
                        "homeTeam",
                        "homeGoals"
                    ]
                )

            if away is None:
                away = first(
                    data,
                    [
                        "away",
                        "awayScore",
                        "away_score",
                        "awayTeam",
                        "awayGoals"
                    ]
                )

            # Some APIs nest the full-time score.
            if home is None or away is None:
                nested = first(
                    data,
                    ["fullTime", "full_time", "ft", "current"],
                    {}
                )

                if isinstance(nested, dict):
                    if home is None:
                        home = first(
                            nested,
                            ["home", "homeScore", "home_score"]
                        )

                    if away is None:
                        away = first(
                            nested,
                            ["away", "awayScore", "away_score"]
                        )

    home = numeric(home)
    away = numeric(away)

    if home is None or away is None:
        return None

    return int(home), int(away)


def norm(value):
    return re.sub(r"[^a-z0-9]", "", str(value).lower())


def poisson_distribution(lam, maximum=12):
    values = []

    for i in range(maximum + 1):
        values.append(
            math.exp(-lam) * (lam ** i) / math.factorial(i)
        )

    total = sum(values)

    if total <= 0:
        return []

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
            probability = ph * pa

            if h > a:
                outcomes["home"] += probability
            elif h == a:
                outcomes["draw"] += probability
            else:
                outcomes["away"] += probability

            if h > 0 and a > 0:
                outcomes["btts_yes"] += probability

            if h + a >= 3:
                outcomes["over_2_5"] += probability
            else:
                outcomes["under_2_5"] += probability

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
        float(value)
        for value in values
        if value is not None
    ]

    if len(values) < 6:
        return None

    pushes = sum(value == line for value in values)
    decisive = len(values) - pushes

    if decisive < 6:
        return None

    if side == "over":
        wins = sum(value > line for value in values)
    elif side == "under":
        wins = sum(value < line for value in values)
    else:
        return None

    return (wins + 1) / (decisive + 2)


def fair_odds(probability):
    if probability is None or probability <= 0:
        return None

    return 1 / probability


def confidence_label(sample):
    if sample >= 15:
        return "Higher sample"
    if sample >= 10:
        return "Moderate sample"
    if sample >= 6:
        return "Limited sample"
    return "Insufficient data"


def add_market(
    output,
    home,
    away,
    market,
    selection,
    probability,
    sample,
    line=None
):
    if probability is None:
        return

    if probability <= 0 or probability >= 1:
        return

    output.append({
        "Match": f"{home} vs {away}",
        "Market": market,
        "Selection": selection,
        "Line": line if line is not None else "-",
        "Probability": probability,
        "Fair odds": fair_odds(probability),
        "Sample": sample,
        "Data confidence": confidence_label(sample)
    })


def analyse_fixture(fixture, history):
    home, away = team_names(fixture)

    if not home or not away or not history:
        return []

    output = []

    goals = goal_model(home, away, history)

    if goals:
        add_market(
            output, home, away, "Full-time result",
            "Home win", goals["home"], goals["sample"]
        )

        add_market(
            output, home, away, "Full-time result",
            "Draw", goals["draw"], goals["sample"]
        )

        add_market(
            output, home, away, "Full-time result",
            "Away win", goals["away"], goals["sample"]
        )

        add_market(
            output, home, away, "Double chance",
            "1X", goals["home"] + goals["draw"], goals["sample"]
        )

        add_market(
            output, home, away, "Double chance",
            "X2", goals["draw"] + goals["away"], goals["sample"]
        )

        add_market(
            output, home, away, "Double chance",
            "12", goals["home"] + goals["away"], goals["sample"]
        )

        denominator = goals["home"] + goals["away"]

        if denominator > 0:
            add_market(
                output, home, away, "Draw no bet",
                "Home", goals["home"] / denominator, goals["sample"]
            )

            add_market(
                output, home, away, "Draw no bet",
                "Away", goals["away"] / denominator, goals["sample"]
            )

        add_market(
            output, home, away, "Both teams to score",
            "Yes", goals["btts_yes"], goals["sample"]
        )

        add_market(
            output, home, away, "Both teams to score",
            "No", goals["btts_no"], goals["sample"]
        )

    market_definitions = [
        ("goals", "Full-time goals", [0.5, 1.5, 2.5, 3.5, 4.5]),
        ("corners", "Full-time corners", [6.5, 7.5, 8.5, 9.5, 10.5, 11.5, 12.5]),
        ("yellow", "Full-time yellow cards", [1.5, 2.5, 3.5, 4.5, 5.5, 6.5]),
        ("first_goals", "First-half goals", [0.5, 1.5, 2.5]),
        ("second_goals", "Second-half goals", [0.5, 1.5, 2.5]),
        ("first_corners", "First-half corners", [2.5, 3.5, 4.5, 5.5, 6.5]),
        ("second_corners", "Second-half corners", [2.5, 3.5, 4.5, 5.5, 6.5]),
        ("first_yellow", "First-half yellow cards", [0.5, 1.5, 2.5, 3.5]),
        ("second_yellow", "Second-half yellow cards", [0.5, 1.5, 2.5, 3.5])
    ]

    for field, market_name, lines in market_definitions:
        values = historical_values(history, field)

        for line in lines:
            for side in ("over", "under"):
                probability = empirical_probability(
                    values,
                    line,
                    side
                )

                add_market(
                    output,
                    home,
                    away,
                    market_name,
                    side.title(),
                    probability,
                    len(values),
                    line
                )

    team_markets = [
        ("goals", "Home team goals", home, [0.5, 1.5, 2.5, 3.5]),
        ("goals", "Away team goals", away, [0.5, 1.5, 2.5, 3.5]),
        ("corners", "Home team corners", home, [1.5, 2.5, 3.5, 4.5, 5.5, 6.5]),
        ("corners", "Away team corners", away, [1.5, 2.5, 3.5, 4.5, 5.5, 6.5]),
        ("yellow", "Home team yellow cards", home, [0.5, 1.5, 2.5, 3.5]),
        ("yellow", "Away team yellow cards", away, [0.5, 1.5, 2.5, 3.5])
    ]

    for field, market_name, team, lines in team_markets:
        values = historical_values(history, field, team)

        for line in lines:
            for side in ("over", "under"):
                probability = empirical_probability(
                    values,
                    line,
                    side
                )

                add_market(
                    output,
                    home,
                    away,
                    market_name,
                    side.title(),
                    probability,
                    len(values),
                    line
                )

    return output
