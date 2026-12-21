import re

from model_engine import team_names, fixture_id, score


def normalize(value):
    return re.sub(r"[^a-z0-9]", "", str(value).lower())


def number(value):
    if isinstance(value, dict):
        for key in ("value", "total", "count", "score"):
            if value.get(key) is not None:
                value = value[key]
                break

    try:
        return float(str(value).replace("%", "").strip())
    except Exception:
        return None


ALIASES = {
    "corners": {
        "corners", "corner", "cornerkicks", "totalcorners"
    },
    "yellow": {
        "yellowcards", "yellowcard", "yellow", "yc"
    },
    "red": {
        "redcards", "redcard", "red"
    },
    "goals": {
        "goals", "goal", "score"
    },
    "shots": {
        "totalshots", "shots"
    }
}


def classify_stat(label):
    label = normalize(label)

    for category, names in ALIASES.items():
        if label in names:
            return category

    return None


def extract_team_stats(payload, home_name, away_name):
    result = {
        "home": {},
        "away": {}
    }

    home_norm = normalize(home_name)
    away_norm = normalize(away_name)

    def walk(node, inherited_team=None):
        if isinstance(node, list):
            for item in node:
                walk(item, inherited_team)
            return

        if not isinstance(node, dict):
            return

        team = inherited_team

        team_obj = node.get("team")

        if isinstance(team_obj, dict):
            team = team_obj.get("name", team)

        if isinstance(node.get("teamName"), str):
            team = node["teamName"]

        if isinstance(node.get("team_name"), str):
            team = node["team_name"]

        if isinstance(team, str):
            nt = normalize(team)

            if nt == home_norm:
                side = "home"
            elif nt == away_norm:
                side = "away"
            else:
                side = None
        else:
            side = None

        label = (
            node.get("type")
            or node.get("name")
            or node.get("label")
            or node.get("statistic")
        )

        if label is not None and side:
            category = classify_stat(label)

            if category:
                value = number(
                    node.get(
                        "value",
                        node.get("total", node.get("count"))
                    )
                )

                if value is not None:
                    result[side][category] = value

        for key, value in node.items():
            category = classify_stat(key)

            if category and side:
                n = number(value)

                if n is not None:
                    result[side][category] = n

            walk(value, team)

    walk(payload)
    return result


def extract_cards(payload, home_name, away_name):
    result = {
        "home": 0.0,
        "away": 0.0
    }

    home_norm = normalize(home_name)
    away_norm = normalize(away_name)

    def walk(node):
        if isinstance(node, list):
            for item in node:
                walk(item)
            return

        if not isinstance(node, dict):
            return

        card_type = normalize(
            str(
                node.get(
                    "type",
                    node.get("card", node.get("name", ""))
                )
            )
        )

        is_yellow = (
            "yellow" in card_type
            or card_type in {"yc", "yellowcard"}
        )

        if is_yellow:
            team = node.get("team")

            if isinstance(team, dict):
                team = team.get("name")

            if team:
                t = normalize(team)

                if t == home_norm:
                    result["home"] += 1
                elif t == away_norm:
                    result["away"] += 1

        for value in node.values():
            if isinstance(value, (dict, list)):
                walk(value)

    walk(payload)
    return result


def completed_fixture(fixture):
    status = str(
        fixture.get("status", fixture.get("matchStatus", ""))
    ).lower()

    if any(
        x in status
        for x in ("finished", "full_time", "completed", "ft")
    ):
        return True

    return score(fixture) is not None


def fixture_date(fixture):
    return str(
        fixture.get(
            "date",
            fixture.get(
                "matchDate",
                fixture.get("utcDate", "")
            )
        )
    )


def build_history(api, selected_fixture, results, history_limit=10):
    home, away = team_names(selected_fixture)

    targets = {
        normalize(home),
        normalize(away)
    }

    relevant = []

    for fixture in results:
        if not completed_fixture(fixture):
            continue

        h, a = team_names(fixture)

        if normalize(h) in targets or normalize(a) in targets:
            relevant.append(fixture)

    relevant.sort(
        key=fixture_date,
        reverse=True
    )

    # Keep recent matches involving either selected team.
    relevant = relevant[:history_limit * 2]

    history = []

    for fixture in relevant:
        fid = fixture_id(fixture)

        if fid is None:
            continue

        h, a = team_names(fixture)
        goals = score(fixture)

        if not h or not a or goals is None:
            continue

        try:
            full_stats = api.statistics(fid, "full")
        except Exception:
            full_stats = {}

        try:
            first_stats = api.statistics(fid, "first")
        except Exception:
            first_stats = {}

        try:
            second_stats = api.statistics(fid, "second")
        except Exception:
            second_stats = {}

        try:
            card_data = api.cards(fid)
        except Exception:
            card_data = {}

        full = extract_team_stats(full_stats, h, a)
        first = extract_team_stats(first_stats, h, a)
        second = extract_team_stats(second_stats, h, a)
        cards = extract_cards(card_data, h, a)

        # Use the full-time statistics endpoint if card events are absent.
        if cards["home"] == 0 and cards["away"] == 0:
            cards["home"] = full["home"].get("yellow")
            cards["away"] = full["away"].get("yellow")

        history.append({
            "home": h,
            "away": a,

            "home_goals": goals[0],
            "away_goals": goals[1],

            "home_corners": full["home"].get("corners"),
            "away_corners": full["away"].get("corners"),

            "home_yellow": cards["home"],
            "away_yellow": cards["away"],

            "home_first_corners": first["home"].get("corners"),
            "away_first_corners": first["away"].get("corners"),

            "home_second_corners": second["home"].get("corners"),
            "away_second_corners": second["away"].get("corners"),

            "home_first_yellow": first["home"].get("yellow"),
            "away_first_yellow": first["away"].get("yellow"),

            "home_second_yellow": second["home"].get("yellow"),
            "away_second_yellow": second["away"].get("yellow"),

            "home_first_goals": first["home"].get("goals"),
            "away_first_goals": first["away"].get("goals"),

            "home_second_goals": second["home"].get("goals"),
            "away_second_goals": second["away"].get("goals")
        })

    return history