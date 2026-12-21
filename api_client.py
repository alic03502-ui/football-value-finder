
import requests
from datetime import date, timedelta

GOAL_BASE = "https://api.goal-api.com/v1"
ODDS_BASE = "https://api.the-odds-api.com/v4"


class GoalAPI:
    def __init__(self, api_key):
        self.api_key = api_key
        self.session = requests.Session()
        self.session.headers.update({
            "Authorization": f"Bearer {api_key}",
            "Accept": "application/json"
        })

    def get(self, endpoint, params=None):
        response = self.session.get(
            GOAL_BASE + endpoint,
            params=params or {},
            timeout=30
        )
        response.raise_for_status()
        data = response.json()

        if isinstance(data, dict):
            if data.get("success") is False:
                raise RuntimeError(str(data.get("error", data)))
            return data.get("data", data)

        return data

    def fixtures(self, match_date):
        return self.get(f"/fixtures/date/{match_date}")

    def historical_results(self, days=120, limit=500):
        end = date.today()
        start = end - timedelta(days=days)

        return self.get("/results", {
            "from": start.isoformat(),
            "to": end.isoformat(),
            "limit": limit,
            "offset": 0
        })

    def statistics(self, fixture_id):
        return self.get(
            f"/fixtures/{fixture_id}/statistics",
            {"half": "full"}
        )

    def live_fixtures(self):
        return self.get("/fixtures/live")


class OddsAPI:
    def __init__(self, api_key):
        self.api_key = api_key

    def soccer_sports(self):
        response = requests.get(
            f"{ODDS_BASE}/sports/",
            params={"apiKey": self.api_key},
            timeout=30
        )
        response.raise_for_status()

        return [
            x for x in response.json()
            if x.get("key", "").startswith("soccer_")
            and x.get("active")
        ]

    def odds(self, sport_key, regions="eu,uk"):
        response = requests.get(
            f"{ODDS_BASE}/sports/{sport_key}/odds/",
            params={
                "apiKey": self.api_key,
                "regions": regions,
                "markets": "h2h,totals,spreads",
                "oddsFormat": "decimal"
            },
            timeout=30
        )
        response.raise_for_status()
        return response.json()


def normalize_fixtures(payload):
    if isinstance(payload, list):
        return payload

    if isinstance(payload, dict):
        for key in ("items", "fixtures", "results"):
            if isinstance(payload.get(key), list):
                return payload[key]

    return []


def team_name(team):
    if isinstance(team, dict):
        return team.get("name", team.get("teamName", "Unknown"))
    return str(team or "Unknown")


def normalize_fixture(row):
    home = row.get("homeTeam", row.get("home_team", row.get("home")))
    away = row.get("awayTeam", row.get("away_team", row.get("away")))

    return {
        "id": str(row.get("id", row.get("fixtureId", ""))),
        "home": team_name(home),
        "away": team_name(away),
        "home_id": (
            home.get("id", home.get("teamId", ""))
            if isinstance(home, dict)
            else row.get("homeTeamId", "")
        ),
        "away_id": (
            away.get("id", away.get("teamId", ""))
            if isinstance(away, dict)
            else row.get("awayTeamId", "")
        ),
        "league": str(row.get("leagueName", row.get("league", "Unknown"))),
        "kickoff": row.get("kickoffUtc", row.get("matchDate", row.get("date", ""))),
        "status": row.get("matchStatus", row.get("status", "Unknown"))
    }
