import time
import MetaTrader5 as mt5


# ================= INIT =================
if not mt5.initialize():
    print("MT5 INIT FAILED")
    quit()

print("INSTITUTIONAL BROKER-CORRECT ENGINE ONLINE")


SYMBOLS = ["EURUSD", "GBPUSD", "USDJPY"]
LOT = 0.01


# ================= GET DATA =================
def tick(symbol):
    return mt5.symbol_info_tick(symbol)


# ================= STRICT BROKER FILLING MODE =================
def get_broker_filling(symbol):

    info = mt5.symbol_info(symbol)

    if info is None:
        return None

    # THIS is the ONLY correct source
    mode = info.filling_mode

    # map safely
    if mode == mt5.ORDER_FILLING_FOK:
        return mt5.ORDER_FILLING_FOK

    if mode == mt5.ORDER_FILLING_IOC:
        return mt5.ORDER_FILLING_IOC

    if mode == mt5.ORDER_FILLING_RETURN:
        return mt5.ORDER_FILLING_RETURN

    return None


# ================= EXECUTION =================
def execute(symbol, direction):

    t = tick(symbol)
    if t is None:
        return False

    price = t.ask if direction == "BUY" else t.bid

    filling = get_broker_filling(symbol)

    if filling is None:
        print("NO VALID FILLING MODE FOR", symbol)
        return False

    request = {
        "action": mt5.TRADE_ACTION_DEAL,
        "symbol": symbol,
        "volume": LOT,
        "type": mt5.ORDER_TYPE_BUY if direction == "BUY" else mt5.ORDER_TYPE_SELL,
        "price": price,
        "deviation": 20,
        "magic": 777001,
        "comment": "BROKER_CORRECT_DESK",
        "type_time": mt5.ORDER_TIME_GTC,
        "type_filling": filling,
    }

    result = mt5.order_send(request)

    if result.retcode == mt5.TRADE_RETCODE_DONE:
        print(f"TRADE EXECUTED: {symbol} {direction}")
        return True

    print("ORDER FAILED")
    print("retcode:", result.retcode)
    print("comment:", result.comment)

    return False


# ================= SIGNAL =================
def signal(symbol):

    t = tick(symbol)
    if t is None:
        return "HOLD"

    return "BUY" if t.ask > t.bid else "SELL"


# ================= MAIN LOOP =================
def run():

    print("RUNNING FINAL BROKER-CORRECT ENGINE")

    while True:

        for s in SYMBOLS:

            sig = signal(s)

            print(s, sig)

            if sig == "HOLD":
                continue

            execute(s, sig)

        time.sleep(60)


run()