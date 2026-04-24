import streamlit as st
import json
import pandas as pd

st.title("📊 Hedge Fund Signal Dashboard")

FILE = "signals.json"

try:
    with open(FILE, "r") as f:
        data = json.load(f)
except:
    data = []


if data:

    df = pd.DataFrame(data)

    st.subheader("Live Signals")
    st.dataframe(df.tail(50))

    st.subheader("Confidence Distribution")
    st.bar_chart(df["confidence"])

    st.subheader("Symbol Activity")
    st.bar_chart(df["symbol"].value_counts())

else:
    st.warning("No signals yet")