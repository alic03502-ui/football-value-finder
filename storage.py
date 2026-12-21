
import sqlite3
from pathlib import Path
from datetime import datetime

DATABASE = Path("data/value_finder.db")


def connect():
    DATABASE.parent.mkdir(parents=True, exist_ok=True)

    connection = sqlite3.connect(DATABASE)
    connection.row_factory = sqlite3.Row

    connection.execute("""
        CREATE TABLE IF NOT EXISTS recommendations (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            created_at TEXT,
            fixture_date TEXT,
            home TEXT,
            away TEXT,
            market TEXT,
            selection TEXT,
            line REAL,
            bookmaker TEXT,
            odds REAL,
            probability REAL,
            fair_odds REAL,
            ev REAL,
            sample INTEGER,
            confidence TEXT,
            units REAL,
            status TEXT DEFAULT 'PENDING'
        )
    """)

    connection.commit()
    return connection


def save_recommendations(recommendations, fixture_date):
    connection = connect()

    for item in recommendations:
        connection.execute("""
            INSERT INTO recommendations (
                created_at,
                fixture_date,
                home,
                away,
                market,
                selection,
                line,
                bookmaker,
                odds,
                probability,
                fair_odds,
                ev,
                sample,
                confidence,
                units,
                status
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'PENDING')
        """, (
            datetime.utcnow().isoformat(),
            fixture_date,
            item.get("home", ""),
            item.get("away", ""),
            item.get("market", ""),
            item.get("selection", ""),
            item.get("line"),
            item.get("bookmaker", ""),
            item.get("odds", 0),
            item.get("probability", 0),
            item.get("fair_odds", 0),
            item.get("ev", 0),
            item.get("sample", 0),
            item.get("confidence", ""),
            item.get("units", 0)
        ))

    connection.commit()
    connection.close()


def get_all():
    connection = connect()

    result = connection.execute("""
        SELECT *
        FROM recommendations
        ORDER BY created_at DESC
    """).fetchall()

    connection.close()

    return [dict(row) for row in result]


def get_recommendations():
    return get_all()


def settle_bet(bet_id, status):
    if status not in ("WIN", "LOSS", "VOID"):
        raise ValueError("Invalid settlement status.")

    connection = connect()

    connection.execute("""
        UPDATE recommendations
        SET status = ?
        WHERE id = ?
    """, (status, int(bet_id)))

    connection.commit()
    connection.close()


def settle_recommendation(bet_id, status):
    settle_bet(bet_id, status)


def get_performance():
    bets = get_all()

    settled = [
        bet for bet in bets
        if bet.get("status") in ("WIN", "LOSS", "VOID")
    ]

    wins = sum(
        bet["status"] == "WIN"
        for bet in settled
    )

    losses = sum(
        bet["status"] == "LOSS"
        for bet in settled
    )

    profit = 0.0
    staked = 0.0

    for bet in settled:
        units = float(bet.get("units") or 0)
        odds = float(bet.get("odds") or 0)

        if bet["status"] == "WIN":
            profit += units * (odds - 1)
            staked += units

        elif bet["status"] == "LOSS":
            profit -= units
            staked += units

    return {
        "settled": len(settled),
        "wins": wins,
        "losses": losses,
        "win_rate": (
            wins / (wins + losses)
            if wins + losses else 0
        ),
        "profit": profit,
        "roi": profit / staked if staked else 0
    }


def performance():
    return get_performance()
            }
