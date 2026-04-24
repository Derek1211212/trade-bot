import pandas as pd
import numpy as np
import yfinance as yf


# ================= CONFIG =================
SYMBOL = "EURUSD=X"
TIMEFRAME = "1m"
PERIOD = "5d"

INITIAL_BALANCE = 1000
RISK_PER_TRADE = 0.02


# ================= DATA =================
def get_data():
    df = yf.download(SYMBOL, interval=TIMEFRAME, period=PERIOD)
    df.dropna(inplace=True)
    return df


# ================= FEATURES =================
def features(df):
    df = df.copy()

    df["ret"] = df["Close"].pct_change()
    df["ma5"] = df["Close"].rolling(5).mean()
    df["ma20"] = df["Close"].rolling(20).mean()
    df["trend"] = df["ma5"] - df["ma20"]
    df["vol"] = df["Close"].rolling(10).std()

    df.dropna(inplace=True)
    return df


# ================= STRATEGY (BASELINE MODEL) =================
def signal(row):
    if row["trend"] > 0 and row["vol"] < row["vol"].rolling(50).mean().iloc[-1]:
        return "BUY"
    elif row["trend"] < 0:
        return "SELL"
    return None


# ================= BACKTEST ENGINE =================
def backtest(df):
    balance = INITIAL_BALANCE
    equity_curve = []

    wins = 0
    losses = 0
    trades = 0

    i = 20

    while i < len(df) - 5:

        row = df.iloc[i]
        sig = signal(row)

        if sig is None:
            equity_curve.append(balance)
            i += 1
            continue

        entry = df.iloc[i + 1]["Close"]
        sl = entry * 0.99
        tp = entry * 1.01

        outcome = None

        # simulate forward candle movement (NO LOOKAHEAD BIAS)
        for j in range(i + 1, i + 5):

            high = df.iloc[j]["High"]
            low = df.iloc[j]["Low"]

            if sig == "BUY":
                if high >= tp:
                    outcome = 1
                    break
                if low <= sl:
                    outcome = 0
                    break

            if sig == "SELL":
                if low <= tp:
                    outcome = 1
                    break
                if high >= sl:
                    outcome = 0
                    break

        if outcome is None:
            outcome = 1 if df.iloc[i + 5]["Close"] > entry else 0

        pnl = balance * RISK_PER_TRADE

        if outcome == 1:
            balance += pnl
            wins += 1
        else:
            balance -= pnl
            losses += 1

        trades += 1
        equity_curve.append(balance)

        i += 1

    return balance, trades, wins, losses, equity_curve


# ================= METRICS =================
def metrics(balance, trades, wins, losses):
    winrate = wins / trades * 100 if trades else 0
    return {
        "final_balance": balance,
        "trades": trades,
        "wins": wins,
        "losses": losses,
        "winrate": winrate
    }


# ================= RUN =================
def run():
    df = get_data()
    df = features(df)

    balance, trades, wins, losses, curve = backtest(df)

    stats = metrics(balance, trades, wins, losses)

    print("\n📊 BACKTEST RESULTS")
    for k, v in stats.items():
        print(f"{k}: {v}")


if __name__ == "__main__":
    run()