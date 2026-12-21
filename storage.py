
import sqlite3
from pathlib import Path
from datetime import datetime

DB = Path("data/value_finder.db")


def connect():
    DB.parent.mkdir(exist_ok=True)

    connection = sqlite3.connect(DB)
    connection.row_factory = sqlite3.Row

    return connection


def initialize():
    with connect() as db:
        db.execute("""
        CREATE TABLE IF NOT EXISTS bets (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            created TEXT,
            fixture TEXT,
            home TEXT,
            away TEXT,
            market TEXT,
            selection TEXT,
            odds REAL,
            probability REAL,
            ev REAL,
            stake REAL,
            result TEXT DEFAULT 'PENDING',
            profit REAL DEFAULT 0
        )
        """)


def save_bet(fixture, market, selection, odds,
             probability, ev, stake):

    with connect() as db:
        db.execute("""
        INSERT INTO bets (
            created, fixture, home, away,
            market, selection, odds,
            probability, ev, stake
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            datetime.utcnow().isoformat(),
            fixture["id"],
            fixture["home"],
            fixture["away"],
            market,
            selection,
            odds,
            probability,
            ev,
            stake
        ))


def get_bets():
    with connect() as db:
        return [
            dict(row)
            for row in db.execute(
                "SELECT * FROM bets ORDER BY id DESC"
            ).fetchall()
        ]


def settle_bet(bet_id, result):
    with connect() as db:
        row = db.execute(
            "SELECT odds, stake FROM bets WHERE id=?",
            (bet_id,)
        ).fetchone()

        if row is None:
            return

        if result == "WON":
            profit = row["stake"] * (row["odds"] - 1)
        elif result == "LOST":
            profit = -row["stake"]
        else:
            profit = 0

        db.execute("""
        UPDATE bets
        SET result=?, profit=?
        WHERE id=?
        """, (result, profit, bet_id))
