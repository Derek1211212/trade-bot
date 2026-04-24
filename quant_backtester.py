import pandas as pd
import numpy as np
import yfinance as yf


# ================= CONFIG =================
SYMBOL = "EURUSD=X"
PERIOD = "5d"
INTERVAL = "1m"

INITIAL_BALANCE = 1000
RISK = 0.02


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
def strategy_trend(row):
    if row["trend"] > 0:
        return "BUY"
    if row["trend"] < 0:
        return "SELL"
    return None


def strategy_mean_reversion(row):
    if row["vol"] < row["vol_mean"]:
        return "BUY"
    if row["vol"] > row["vol_mean"]:
        return "SELL"
    return None


def strategy_momentum(row):
    if row["ret"] > 0:
        return "BUY"
    if row["ret"] < 0:
        return "SELL"
    return None


STRATEGIES = {
    "trend": strategy_trend,
    "mean_rev": strategy_mean_reversion,
    "momentum": strategy_momentum
}


# ================= BACKTEST SINGLE STRATEGY =================
def backtest_strategy(df, strategy_func):
    balance = INITIAL_BALANCE
    returns = []

    trades = 0
    wins = 0

    i = 20

    while i < len(df) - 5:

        row = df.iloc[i]
        sig = strategy_func(row)

        if sig is None:
            i += 1
            continue

        entry = df.iloc[i + 1]["Close"]
        tp = entry * 1.01
        sl = entry * 0.99

        outcome = 0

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

        pnl = balance * RISK

        if outcome == 1:
            balance += pnl
            wins += 1
        else:
            balance -= pnl

        returns.append(pnl / balance)
        trades += 1

        i += 1

    return balance, np.array(returns), trades, wins


# ================= SHARPE RATIO =================
def sharpe(returns):
    if len(returns) == 0:
        return 0

    mean = np.mean(returns)
    std = np.std(returns)

    if std == 0:
        return 0

    return (mean / std) * np.sqrt(252)


# ================= WALK FORWARD =================
def walk_forward(df, strategy_func, window=500):
    results = []

    for start in range(0, len(df) - window, window // 2):
        train = df.iloc[start:start + window]
        test = df.iloc[start + window:start + window + window // 2]

        if len(test) < 50:
            continue

        _, returns, _, _ = backtest_strategy(test, strategy_func)

        results.append(np.mean(returns))

    return np.mean(results) if results else 0


# ================= MULTI STRATEGY ENGINE =================
def run():
    df = get_data()
    df = features(df)

    # add rolling volatility mean
    df["vol_mean"] = df["vol"].rolling(50).mean()

    print("\n📊 QUANT RESEARCH REPORT\n")

    for name, strat in STRATEGIES.items():

        balance, returns, trades, wins = backtest_strategy(df, strat)

        sr = sharpe(returns)
        wf = walk_forward(df, strat)

        winrate = wins / trades * 100 if trades else 0

        print(f"--- {name.upper()} ---")
        print(f"Final Balance: {balance:.2f}")
        print(f"Trades: {trades}")
        print(f"Winrate: {winrate:.2f}%")
        print(f"Sharpe: {sr:.2f}")
        print(f"Walk-forward score: {wf:.4f}")
        print()


if __name__ == "__main__":
    run()