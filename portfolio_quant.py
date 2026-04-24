import pandas as pd
import numpy as np
import yfinance as yf


# ================= CONFIG =================
SYMBOL = "EURUSD=X"
PERIOD = "5d"
INTERVAL = "1m"

INITIAL_CAPITAL = 1000
RISK_PER_STRATEGY = 0.3  # max allocation per strategy


# ================= DATA =================
def get_data():
    df = yf.download(SYMBOL, interval=INTERVAL, period=PERIOD)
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


# ================= STRATEGIES =================
def strat_trend(row):
    if row["trend"] > 0:
        return 1
    if row["trend"] < 0:
        return -1
    return 0


def strat_momentum(row):
    if row["ret"] > 0:
        return 1
    if row["ret"] < 0:
        return -1
    return 0


def strat_mean_rev(row):
    if row["vol"] < row["vol_mean"]:
        return 1
    if row["vol"] > row["vol_mean"]:
        return -1
    return 0


STRATEGIES = {
    "trend": strat_trend,
    "momentum": strat_momentum,
    "mean_rev": strat_mean_rev
}


# ================= BACKTEST SINGLE =================
def backtest(df, strategy):
    balance = INITIAL_CAPITAL
    returns = []

    for i in range(20, len(df) - 5):

        row = df.iloc[i]
        sig = strategy(row)

        if sig == 0:
            continue

        entry = df.iloc[i + 1]["Close"]
        exit_price = df.iloc[i + 5]["Close"]

        pnl = (exit_price - entry) * sig

        balance += pnl
        returns.append(pnl / balance)

    return balance, np.array(returns)


# ================= SHARPE =================
def sharpe(returns):
    if len(returns) == 0:
        return 0
    return np.mean(returns) / (np.std(returns) + 1e-9) * np.sqrt(252)


# ================= PORTFOLIO ALLOCATOR =================
def allocate_weights(metrics):
    sharpe_scores = np.array([m["sharpe"] for m in metrics])

    # softmax weighting (institutional approach)
    exp = np.exp(sharpe_scores - np.max(sharpe_scores))
    weights = exp / np.sum(exp)

    return weights


# ================= PORTFOLIO BACKTEST =================
def run():
    df = get_data()
    df = features(df)

    df["vol_mean"] = df["vol"].rolling(50).mean()

    results = []

    print("\n📊 STRATEGY PERFORMANCE\n")

    # STEP 1: evaluate strategies individually
    for name, strat in STRATEGIES.items():

        balance, returns = backtest(df, strat)
        sr = sharpe(returns)

        results.append({
            "name": name,
            "final": balance,
            "sharpe": sr
        })

        print(f"{name}")
        print(f"  Balance: {balance:.2f}")
        print(f"  Sharpe: {sr:.3f}\n")

    # STEP 2: allocate capital
    weights = allocate_weights(results)

    print("\n📊 PORTFOLIO ALLOCATION\n")

    portfolio_return = 0

    for i, r in enumerate(results):
        weight = weights[i]

        contribution = r["final"] * weight
        portfolio_return += contribution

        print(f"{r['name']}: weight={round(weight,3)}")

    print("\n💰 PORTFOLIO RESULT")
    print(f"Final Value: {portfolio_return:.2f}")


if __name__ == "__main__":
    run()