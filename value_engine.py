
import math


def poisson_probability(lam, line, over=True):
    if lam <= 0:
        return None

    # Half-goal lines only. Integer lines require push-aware settlement.
    if float(line) % 1 == 0:
        return None

    cutoff = math.floor(float(line))

    under = sum(
        math.exp(-lam) * lam**k / math.factorial(k)
        for k in range(cutoff + 1)
    )

    return 1 - under if over else under


def fair_odds(probability):
    if probability <= 0 or probability >= 1:
        return None

    return 1 / probability


def expected_value(probability, odds):
    return probability * odds - 1


def fractional_kelly(probability, odds, fraction=0.25):
    if odds <= 1:
        return 0

    b = odds - 1

    kelly = (
        b * probability - (1 - probability)
    ) / b

    return max(0, kelly * fraction)


def calculate_value(
    probability,
    odds,
    bankroll,
    min_ev=0.03,
    kelly_fraction=0.25
):
    if probability is None or odds is None:
        return None

    ev = expected_value(probability, odds)

    if ev < min_ev:
        return None

    stake_fraction = min(
        fractional_kelly(probability, odds, kelly_fraction),
        0.02
    )

    return {
        "probability": round(probability * 100, 2),
        "fair_odds": round(fair_odds(probability), 3),
        "bookmaker_odds": odds,
        "EV": round(ev * 100, 2),
        "edge": round(
            (probability - 1 / odds) * 100, 2
        ),
        "stake": round(bankroll * stake_fraction, 2)
    }


def estimate_goal_markets(home_goals, away_goals):
    """
    Preliminary independent Poisson model.
    Inputs are expected home and away goals, not raw match scores.
    """
    if home_goals <= 0 or away_goals <= 0:
        return []

    home_distribution = [
        math.exp(-home_goals) *
        home_goals**i / math.factorial(i)
        for i in range(10)
    ]

    away_distribution = [
        math.exp(-away_goals) *
        away_goals**i / math.factorial(i)
        for i in range(10)
    ]

    home_win = 0
    draw = 0
    away_win = 0
    btts = 0

    for h in range(10):
        for a in range(10):
            p = home_distribution[h] * away_distribution[a]

            if h > a:
                home_win += p
            elif h == a:
                draw += p
            else:
                away_win += p

            if h > 0 and a > 0:
                btts += p

    return [
        {"market": "1X2", "selection": "Home", "probability": home_win},
        {"market": "1X2", "selection": "Draw", "probability": draw},
        {"market": "1X2", "selection": "Away", "probability": away_win},
        {"market": "BTTS", "selection": "Yes", "probability": btts},
        {"market": "BTTS", "selection": "No", "probability": 1-btts}
    ]
