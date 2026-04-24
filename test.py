

import requests

TOKEN = "8706586704:AAFmCKXlC7YhmR6-zkt7fTABL8SnaRQ_xkQ"
CHAT_ID = "8235513426"

url = f"https://api.telegram.org/bot{TOKEN}/sendMessage"

requests.post(url, data={
    "chat_id": CHAT_ID,
    "text": "Bot is working ✅"
})