"""
恐怖強欲指数（Fear & Greed Index）通知Bot

毎日1回、恐怖強欲指数（FGI）とビットコイン価格をチェックして、
・FGIが閾値以下（極度の恐怖）になったら「買い場のサイン」を
・自分で記録した購入価格の3倍・4倍に届いたら「売却の目安」を
スマホ（ntfy）やDiscordに通知します。

取引所のAPIキーは不要です。売買は一切しません。
最終的な売買の判断と操作は、必ずご自身で行ってください。
"""

import csv
import json
import os
import sys
from datetime import datetime

import requests

# === 設定（自由に変更できます） ===
FEAR_THRESHOLD = 10        # FGIがこの値以下なら「買い場のサイン」を通知
HISTORY_DAYS = 7           # 何日分のFGIを見て、恐怖が何日続いているか数えるか
SELL_HALF_MULTIPLE = 3.0   # 購入価格の3倍で「半分売却の目安」を通知
SELL_FULL_MULTIPLE = 4.0   # 購入価格の4倍で「残りを売却する目安」を通知
BUY_FILE = "my_buys.csv"   # 購入記録。python3 notify.py --buy で自動的に書き込まれます

# 通知先（どちらか一方、または両方を環境変数で設定）
NTFY_TOPIC = os.getenv("NTFY_TOPIC", "")
DISCORD_WEBHOOK_URL = os.getenv("DISCORD_WEBHOOK_URL", "")

FGI_URL = "https://api.alternative.me/fng/"
COINCHECK_TICKER_URL = "https://coincheck.com/api/ticker"
COINGECKO_PRICE_URL = "https://api.coingecko.com/api/v3/simple/price"
TIMEOUT = 15


# === データ取得 ===
def fetch_fgi_history(days=HISTORY_DAYS):
    """新しい順にFGIのリストを返す。例: [{'value': 8, 'label': 'Extreme Fear'}, ...]"""
    res = requests.get(FGI_URL, params={"limit": days}, timeout=TIMEOUT)
    res.raise_for_status()
    data = res.json()["data"]
    return [{"value": int(d["value"]), "label": d["value_classification"]} for d in data]


def count_fear_streak(history, threshold=FEAR_THRESHOLD):
    """今日から数えて、FGIが閾値以下の日が何日続いているか"""
    streak = 0
    for day in history:
        if day["value"] <= threshold:
            streak += 1
        else:
            break
    return streak


def fetch_btc_price_jpy():
    """BTCの円建て価格。Coincheckの公開API（キー不要）→だめならCoinGecko"""
    try:
        res = requests.get(COINCHECK_TICKER_URL, timeout=TIMEOUT)
        res.raise_for_status()
        return float(res.json()["last"])
    except Exception:
        res = requests.get(
            COINGECKO_PRICE_URL,
            params={"ids": "bitcoin", "vs_currencies": "jpy"},
            timeout=TIMEOUT,
        )
        res.raise_for_status()
        return float(res.json()["bitcoin"]["jpy"])


def load_buys(path=BUY_FILE):
    """my_buys.csv を読む。列: date,price,status（status は hold / half / sold）"""
    if not os.path.exists(path):
        return []
    buys = []
    with open(path, newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            try:
                price = float(str(row.get("price", "")).replace(",", ""))
            except ValueError:
                continue
            status = (row.get("status") or "hold").strip().lower()
            buys.append({"date": (row.get("date") or "").strip(), "price": price, "status": status})
    return buys


# === 判定 ===
def build_messages(history, price, buys):
    messages = []
    today = history[0]
    streak = count_fear_streak(history)

    if today["value"] <= FEAR_THRESHOLD:
        messages.append(
            f"【買い場のサイン】恐怖強欲指数が {today['value']}（{today['label']}）です。"
            f"閾値 {FEAR_THRESHOLD} 以下が {streak} 日続いています。"
            f"BTC価格は約 {price:,.0f} 円。あらかじめ決めた金額で買うタイミングです。"
        )

    for b in buys:
        if b["status"] == "sold":
            continue
        multiple = price / b["price"]
        if multiple >= SELL_FULL_MULTIPLE:
            messages.append(
                f"【売却の目安】{b['date']} に {b['price']:,.0f} 円で買った分が "
                f"{multiple:.1f} 倍になりました。残りを売却する目安です。"
            )
        elif multiple >= SELL_HALF_MULTIPLE and b["status"] != "half":
            messages.append(
                f"【売却の目安】{b['date']} に {b['price']:,.0f} 円で買った分が "
                f"{multiple:.1f} 倍になりました。半分を売却する目安です。"
            )
    return messages


# === 通知 ===
def send_notification(title, body):
    sent = False
    if NTFY_TOPIC:
        try:
            res = requests.post(
                "https://ntfy.sh/",
                data=json.dumps(
                    {"topic": NTFY_TOPIC, "title": title, "message": body, "priority": 4},
                    ensure_ascii=False,
                ).encode("utf-8"),
                headers={"Content-Type": "application/json"},
                timeout=TIMEOUT,
            )
            res.raise_for_status()
            sent = True
        except Exception as e:
            print(f"ntfyへの通知に失敗しました: {e}")
    if DISCORD_WEBHOOK_URL:
        try:
            res = requests.post(
                DISCORD_WEBHOOK_URL,
                json={"content": f"**{title}**\n{body}"[:2000]},
                timeout=TIMEOUT,
            )
            res.raise_for_status()
            sent = True
        except Exception as e:
            print(f"Discordへの通知に失敗しました: {e}")
    if not NTFY_TOPIC and not DISCORD_WEBHOOK_URL:
        print("（通知先が未設定のため、画面表示のみです）")
    return sent


# === 購入記録（コマンドで追記・更新） ===
def save_buys(buys, path=BUY_FILE):
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["date", "price", "status"])
        for b in buys:
            w.writerow([b["date"], int(b["price"]), b["status"]])


def show_buys(buys):
    if not buys:
        print("購入記録はまだありません")
        return
    names = {"hold": "保有中", "half": "半分売却済み", "sold": "売却済み"}
    for i, b in enumerate(buys, 1):
        print(f"{i}: {b['date']}  {b['price']:,.0f}円  {names.get(b['status'], b['status'])}")


def record_command(args):
    """--buy [価格] / --half 番号 / --sold 番号 / --list"""
    buys = load_buys()
    cmd = args[0]
    if cmd == "--list":
        show_buys(buys)
        return
    if cmd == "--buy":
        if len(args) > 1:
            try:
                price = float(args[1].replace(",", "").replace("円", ""))
            except ValueError:
                print("価格は数字で指定してください（例：python3 notify.py --buy 15000000）")
                return
        else:
            price = fetch_btc_price_jpy()
            print(f"現在のBTC価格 {price:,.0f}円 で記録します（実際に買った価格を記録したいときは python3 notify.py --buy 価格）")
        buys.append({"date": datetime.now().strftime("%Y-%m-%d"), "price": price, "status": "hold"})
        save_buys(buys)
        print("購入を記録しました")
        show_buys(buys)
        return
    if cmd in ("--half", "--sold"):
        if len(args) < 2 or not args[1].isdigit() or not 1 <= int(args[1]) <= len(buys):
            print("番号を指定してください。番号は python3 notify.py --list で確認できます")
            show_buys(buys)
            return
        buys[int(args[1]) - 1]["status"] = cmd[2:]
        save_buys(buys)
        print("記録を更新しました")
        show_buys(buys)


def main():
    if len(sys.argv) > 1 and sys.argv[1] in ("--buy", "--half", "--sold", "--list"):
        record_command(sys.argv[1:])
        return

    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    print(f"[{now}] 恐怖強欲指数チェック開始")

    if "--test" in sys.argv:
        if send_notification("テスト通知", "通知Botの設定ができました。"):
            print("テスト通知を送りました")
        return

    try:
        history = fetch_fgi_history()
        price = fetch_btc_price_jpy()
    except Exception as e:
        print(f"データ取得に失敗しました: {e}")
        send_notification("データ取得エラー", f"恐怖強欲指数または価格を取得できませんでした: {e}")
        return

    print(f"FGI={history[0]['value']}（{history[0]['label']}）, BTC価格={price:,.0f}円")

    messages = build_messages(history, price, load_buys())
    if not messages:
        print("今日は通知することはありません")
        return

    for m in messages:
        print(m)
    if send_notification("恐怖に負けるな、買え", "\n\n".join(messages)):
        print("通知しました")


if __name__ == "__main__":
    main()
