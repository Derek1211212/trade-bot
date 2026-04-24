import time
import json
import requests
import pandas as pd
import numpy as np
import yfinance as yf
import torch
import torch.nn as nn


# ================= LOAD CONFIG =================
def load_config():
    with open("config.json", "r") as f:
        return json.load(f)

CONFIG = load_config()


# ================= TELEGRAM =================
TOKEN = "8706586704:AAFmCKXlC7YhmR6-zkt7fTABL8SnaRQ_xkQ"
CHAT_ID = "8235513426"


def send(msg):
    try:
        requests.post(
            f"https://api.telegram.org/bot{TOKEN}/sendMessage",
            data={"chat_id": CHAT_ID, "text": str(msg)}
        )
    except:
        pass


# ================= SAFE SCALAR ENGINE =================
def f(x):
    if isinstance(x, pd.Series):
        return float(x.values[-1])
    if isinstance(x, pd.DataFrame):
        return float(x.values[-1][0])
    if isinstance(x, np.ndarray):
        return float(x.reshape(-1)[-1])
    return float(x)


# ================= DATA =================
def get_data(symbol):
    df = yf.download(symbol, interval="1m", period="5d", progress=False)
    df = df.dropna()
    return df


# ================= FEATURES =================
def features(df):
    df = df.copy()

    df["ret"] = df["Close"].pct_change()
    df["vol"] = df["Close"].rolling(20).std()
    df["ma5"] = df["Close"].rolling(5).mean()
    df["ma20"] = df["Close"].rolling(20).mean()
    df["trend"] = df["ma5"] - df["ma20"]
    df["momentum"] = df["Close"] - df["Close"].shift(5)

    return df.dropna()


# ================= REGIME =================
def regime(df):
    df = features(df)

    vol = f(df["vol"].iloc[-1])
    avg_vol = f(df["vol"].mean())
    trend = f(df["trend"].iloc[-1])

    if vol > avg_vol * 2:
        return "HIGH_VOL"
    if abs(trend) < 0.00003:
        return "CHOP"
    return "OK"


# ================= MODEL =================
class LSTM(nn.Module):
    def __init__(self, input_size=4, hidden=32):
        super().__init__()
        self.lstm = nn.LSTM(input_size, hidden, batch_first=True)
        self.fc = nn.Linear(hidden, 1)
        self.sigmoid = nn.Sigmoid()

    def forward(self, x):
        x, _ = self.lstm(x)
        x = x[:, -1]
        return self.sigmoid(self.fc(x))


model = LSTM()
opt = torch.optim.Adam(model.parameters(), lr=0.001)
loss_fn = nn.BCELoss()


# ================= TRAIN =================
def train(df):
    df = features(df)

    seq_len = CONFIG["seq_len"]

    if len(df) < seq_len + 50:
        return

    X, y = [], []

    arr = df[["ret", "vol", "trend", "momentum"]].values

    for i in range(len(arr) - seq_len - 3):
        X.append(arr[i:i + seq_len])

        y.append(
            1 if f(df["Close"].iloc[i + seq_len + 3])
            > f(df["Close"].iloc[i + seq_len])
            else 0
        )

    X = torch.tensor(np.array(X), dtype=torch.float32)
    y = torch.tensor(np.array(y), dtype=torch.float32)

    for _ in range(2):
        pred = model(X).squeeze()
        loss = loss_fn(pred, y)

        opt.zero_grad()
        loss.backward()
        opt.step()


# ================= ALPHA ENGINE =================
def alpha(df):

    df = features(df)

    seq_len = CONFIG["seq_len"]

    seq = df[["ret", "vol", "trend", "momentum"]].tail(seq_len).values
    x = torch.tensor(np.array(seq), dtype=torch.float32).unsqueeze(0)

    prob = f(model(x).item())

    trend = f(df["trend"].iloc[-1])
    momentum = f(df["momentum"].iloc[-1])

    score = prob

    if trend > 0 and momentum > 0:
        score += 0.08
    elif trend < 0 and momentum < 0:
        score += 0.08
    else:
        score -= 0.05

    return max(0.0, min(score, 0.99))


# ================= SIGNAL ENGINE =================
def signal_engine(df):

    reg = regime(df)

    if reg != "OK":
        return None, reg

    score = alpha(df)

    direction = "BUY" if score > 0.5 else "SELL"

    entry = f(df["Close"].iloc[-1])
    vol = f(df["vol"].iloc[-1])

    sl = entry - (vol * 2.5) if direction == "BUY" else entry + (vol * 2.5)
    tp = entry + (vol * 4.0) if direction == "BUY" else entry - (vol * 4.0)

    return {
        "score": float(score),
        "direction": direction,
        "entry": float(entry),
        "sl": float(sl),
        "tp": float(tp),
        "regime": reg
    }, reg


# ================= MAIN LOOP =================
def run():

    print(" SIGNAL LAB v2 (CONFIG DRIVEN) ONLINE")
    send(" SIGNAL LAB v2 STARTED")

    min_conf = CONFIG["min_confidence"]

    while True:

        print("\n================ NEW CYCLE ================\n")

        for symbol in CONFIG["symbols"]:

            df = get_data(symbol)

            if len(df) < 100:
                print(symbol, "SKIP: insufficient data")
                continue

            df = features(df)

            train(df)

            signal, reg = signal_engine(df)

            if signal is None:
                print(symbol, "SKIP:", reg)
                continue

            score = signal["score"]

            # ================= CONFIDENCE FILTER =================
            if score < min_conf:
                print(f"""
{symbol} SKIPPED
LOW CONFIDENCE SIGNAL
Score: {round(score,3)}
Required: {min_conf}
Regime: {reg}
""")
                continue

            print(f"""
{symbol}
ALPHA: {round(score,3)}
DIR: {signal['direction']}
ENTRY: {round(signal['entry'],5)}
SL: {round(signal['sl'],5)}
TP: {round(signal['tp'],5)}
REGIME: {signal['regime']}
""")

            send(f"""
   SIGNAL LAB v2

Pair: {symbol}
Direction: {signal['direction']}
Confidence: {round(score,2)}

Entry: {round(signal['entry'],5)}
SL: {round(signal['sl'],5)}
TP: {round(signal['tp'],5)}

Min Confidence: {min_conf}
""")

        time.sleep(60)


run()