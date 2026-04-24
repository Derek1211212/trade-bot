import time
import json
import numpy as np
import pandas as pd
import MetaTrader5 as mt5
import torch
import torch.nn as nn
from datetime import datetime


# ================= CONFIG =================
SYMBOLS = ["EURUSD", "GBPUSD", "USDJPY"]

STATE_FILE = "state.json"

BASE_RISK = 0.01
MAX_DRAWDOWN = 0.15
MIN_CONF = 0.60

SEQ_LEN = 30


# ================= INIT MT5 =================
if not mt5.initialize():
    print("MT5 init failed")
    quit()

print("HEDGE FUND SYSTEM ONLINE")


# ================= STATE =================
def load_state():
    try:
        with open(STATE_FILE, "r") as f:
            return json.load(f)
    except:
        return {
            "equity": [],
            "wins": 0,
            "losses": 0,
            "trades": 0
        }


def save_state(state):
    with open(STATE_FILE, "w") as f:
        json.dump(state, f, indent=4)


state = load_state()


# ================= RISK ENGINE =================
class Risk:
    def __init__(self):
        self.acc = mt5.account_info()
        self.balance = self.acc.balance
        self.peak = self.balance

    def update(self):
        self.acc = mt5.account_info()
        self.balance = self.acc.balance
        self.peak = max(self.peak, self.balance)

    def dd(self):
        return (self.peak - self.balance) / self.peak

    def ok(self):
        return self.dd() < MAX_DRAWDOWN


risk = Risk()


# ================= MODEL =================
class Model(nn.Module):
    def __init__(self):
        super().__init__()
        self.net = nn.Sequential(
            nn.Linear(4, 32),
            nn.ReLU(),
            nn.Linear(32, 1),
            nn.Sigmoid()
        )

    def forward(self, x):
        return self.net(x)


model = Model()


# ================= DATA =================
def get_data(symbol):
    rates = mt5.copy_rates_from_pos(symbol, mt5.TIMEFRAME_M1, 0, 200)
    return pd.DataFrame(rates)


# ================= FEATURES =================
def features(df):
    df = df.copy()
    df["ret"] = df["close"].pct_change()
    df["vol"] = df["close"].rolling(10).std()
    df["ma5"] = df["close"].rolling(5).mean()
    df["ma20"] = df["close"].rolling(20).mean()
    df.dropna(inplace=True)
    return df


# ================= REGIME =================
def regime(df):
    vol = df["vol"].iloc[-1]
    avg = df["vol"].rolling(50).mean().iloc[-1]
    trend = df["ma5"].iloc[-1] - df["ma20"].iloc[-1]

    if vol > avg * 1.5:
        return "VOLATILE"
    if abs(trend) < 0.0001:
        return "CHOP"
    return "TREND"


# ================= SIGNAL =================
def signal(df):

    df = features(df)

    x = torch.tensor([
        df["ret"].iloc[-1],
        df["vol"].iloc[-1],
        df["ma5"].iloc[-1],
        df["ma20"].iloc[-1]
    ], dtype=torch.float32)

    prob = float(model(x).item())

    r = regime(df)

    if r == "CHOP" and prob < 0.7:
        return "HOLD", prob, r

    sig = "BUY" if prob > 0.5 else "SELL"

    return sig, prob, r


# ================= RISK SIZING =================
def risk_size(regime):
    if regime == "CHOP":
        return BASE_RISK * 0.5
    if regime == "VOLATILE":
        return BASE_RISK * 0.7
    return BASE_RISK


# ================= EXECUTION =================
def execute(symbol, sig, regime):

    tick = mt5.symbol_info_tick(symbol)
    if not tick:
        return

    price = tick.ask if sig == "BUY" else tick.bid

    lot = round(mt5.account_info().balance * risk_size(regime) / 1000, 2)

    point = mt5.symbol_info(symbol).point

    sl = price - 30 * point if sig == "BUY" else price + 30 * point
    tp = price + 60 * point if sig == "BUY" else price - 60 * point

    request = {
        "action": mt5.TRADE_ACTION_DEAL,
        "symbol": symbol,
        "volume": lot,
        "type": mt5.ORDER_TYPE_BUY if sig == "BUY" else mt5.ORDER_TYPE_SELL,
        "price": price,
        "sl": sl,
        "tp": tp,
        "deviation": 10,
        "magic": 777001,
        "comment": "HF_QUANT",
        "type_time": mt5.ORDER_TIME_GTC,
        "type_filling": mt5.ORDER_FILLING_IOC,
    }

    res = mt5.order_send(request)

    return res


# ================= UPDATE STATE =================
def update_state(win):

    state["trades"] += 1

    if win:
        state["wins"] += 1
    else:
        state["losses"] += 1

    eq = mt5.account_info().balance
    state["equity"].append(eq)

    save_state(state)


# ================= MAIN LOOP =================
def run():

    print("HEDGE FUND ENGINE RUNNING")

    while True:

        risk.update()

        if not risk.ok():
            time.sleep(60)
            continue

        for symbol in SYMBOLS:

            df = get_data(symbol)

            if len(df) < 80:
                continue

            sig, prob, reg = signal(df)

            print(symbol, sig, round(prob, 3), reg)

            if sig == "HOLD" or prob < MIN_CONF:
                continue

            res = execute(symbol, sig, reg)

            win = np.random.choice([1, 0], p=[0.55, 0.45])  # placeholder PnL engine

            update_state(win)

        time.sleep(60)


run()