import requests
import streamlit as st

GOAL_BASE = "https://api.goal-api.com/v1"
ODDS_BASE = "https://api.the-odds-api.com/v4"


def setting(name, default=""):
    try:
        return st.secrets.get(name, default)
    except Exception:
        return default


def unwrap(data):
    if isinstance(data, dict) and "data" in data:
        return data["data"]
    return data


def to_list(data):
    data = unwrap(data)

    if isinstance(data, list):
        return data

    if isinstance(data, dict):
        for key in ("fixtures", "matches", "results", "items"):
            if isinstance(data.get(key), list):
                return data[key]

    return []


class GoalAPI:

    def __init__(self):
        self.key = setting("GOAL_API_KEY")
        self.base = setting("GOAL_API_BASE", GOAL_BASE).rstrip("/")

        self.session = requests.Session()
        self.session.headers.update({
            "Authorization": f"Bearer {self.key}",
            "Accept": "application/json"
        })

    def get(self, path, params=None):

        if not self.key:
            raise RuntimeError("GOAL_API_KEY is missing from Streamlit secrets.")

        url = path if path.startswith("http") else self.base + "/" + path.lstrip("/")

        response = self.session.get(
            url,
            params=params,
            timeout=35
        )

        response.raise_for_status()
        return unwrap(response.json())

    @st.cache_data(ttl=900, show_spinner=False)
    def fixtures(_self, day):

        path = setting(
            "GOAL_FIXTURES_PATH",
            "/fixtures/date/{date}"
        ).format(date=day)

        return to_list(_self.get(path))

    @st.cache_data(ttl=1800, show_spinner=False)
    def results(_self, start, end, limit=200, offset=0):

        path = setting("GOAL_RESULTS_PATH", "/results")

        data = _self.get(
            path,
            {
                "from": start,
                "to": end,
                "limit": limit,
                "offset": offset
            }
        )

        return to_list(data)

    @st.cache_data(ttl=3600, show_spinner=False)
    def statistics(_self, fixture_id, half="full"):

        path = setting(
            "GOAL_STATISTICS_PATH",
            "/fixtures/{id}/statistics?half={half}"
        ).format(
            id=fixture_id,
            half=half
        )

        return _self.get(path)

    @st.cache_data(ttl=3600, show_spinner=False)
    def cards(_self, fixture_id):

        path = setting(
            "GOAL_CARDS_PATH",
            "/fixtures/{id}/cards"
        ).format(id=fixture_id)

        return _self.get(path)

    def test_connection(self):
        return self.get("/leagues")


class OddsAPI:

    def __init__(self):
        self.key = setting("THE_ODDS_API_KEY")
        self.session = requests.Session()

    def get(self, path, params=None):

        if not self.key:
            raise RuntimeError("THE_ODDS_API_KEY is missing from Streamlit secrets.")

        params = dict(params or {})
        params["apiKey"] = self.key

        response = self.session.get(
            ODDS_BASE + path,
            params=params,
            timeout=45
        )

        response.raise_for_status()
        return response.json()

    def sports(self):
        return self.get("/sports/")

    def odds(self, sport_key, markets, regions="uk,eu"):

        return self.get(
            f"/sports/{sport_key}/odds/",
            {
                "regions": regions,
                "markets": ",".join(markets),
                "oddsFormat": "decimal",
                "dateFormat": "iso"
            }
        )    
