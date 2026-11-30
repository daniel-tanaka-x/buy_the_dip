# Buy The Dip（恐怖強欲指数 通知Bot）

『恐怖に負けるな、買え』（Daniel Tanaka）の実践編で使うプログラムです。

恐怖強欲指数（Fear & Greed Index）とビットコイン価格を毎日チェックして、

- FGIが閾値（初期設定 10）以下になったら「買い場のサイン」
- `my_buys.csv` に記録した購入価格の 3倍で「半分を売却する目安」、4倍で「残りを売却する目安」

をスマホ（ntfy）や Discord に通知します。

**取引所のAPIキーは不要で、売買は一切しません。** 売買の判断と操作は、通知を見たご自身で行ってください。

## 実行環境

Python 3.9 以上（Mac / Linux）

## セットアップ

リポジトリをクローンします：
```bash
git clone https://github.com/daniel-tanaka-x/buy_the_dip.git
cd buy_the_dip
```

仮想環境を作って有効化します：
```bash
python3 -m venv venv
source venv/bin/activate
```

ライブラリをインストールします（requests だけです）：
```bash
pip install --upgrade pip
pip install requests
```

## 通知先の設定

### ntfy（おすすめ・登録不要）

1. スマホに ntfy アプリ（iPhone / Android）をインストールします。
2. アプリの「＋」からトピック名を登録します。トピック名を知っている人は誰でも通知を読めるので、推測されにくい名前にしてください（例：`fear-btc-7k2q9x`）。使える文字は英数字・ハイフン・アンダースコアです。
3. 同じトピック名を環境変数に設定します：
```bash
echo 'export NTFY_TOPIC="あなたのトピック名"' >> ~/.zshrc
source ~/.zshrc
echo $NTFY_TOPIC
```

### Discord（任意）

Discord のチャンネル設定 →「連携サービス」→「ウェブフック」で Webhook URL を作り、環境変数に設定します：
```bash
echo 'export DISCORD_WEBHOOK_URL="https://discord.com/api/webhooks/..."' >> ~/.zshrc
source ~/.zshrc
```

ntfy と Discord は両方設定すると、両方に届きます。

## 使い方

テスト通知を送ります：
```bash
python3 notify.py --test
```

チェックを実行します：
```bash
python3 notify.py
```

条件を満たした日だけ通知が届きます。満たさない日は「今日は通知することはありません」と表示されるだけです。

## 購入記録（コマンドで記録できます）

通知を見てビットコインを買ったら、次のコマンドで記録します。ファイルを直接編集する必要はありません。

```bash
python3 notify.py --buy            # 今の価格と今日の日付で記録
python3 notify.py --buy 15000000   # 実際に買った価格（1BTCあたりの円）で記録
python3 notify.py --list           # 記録の一覧と番号を表示
python3 notify.py --half 1         # 1番の記録を「半分売却済み」にする
python3 notify.py --sold 1         # 1番の記録を「売却済み」にする（通知が止まる）
```

記録は `my_buys.csv` に保存されます。保有中の分は購入価格の3倍・4倍で、半分売却済みの分は4倍で通知が届きます。記録しなくても、買い場のサインは届きます。

## 設定の変更

`notify.py` の冒頭で変更できます。

| 項目 | 初期値 | 意味 |
|---|---|---|
| `FEAR_THRESHOLD` | 10 | この値以下で買い場のサイン |
| `HISTORY_DAYS` | 7 | 恐怖の連続日数を数える日数 |
| `SELL_HALF_MULTIPLE` | 3.0 | 半分売却の目安（購入価格の倍率） |
| `SELL_FULL_MULTIPLE` | 4.0 | 残りを売却する目安 |

## 自動実行（cron）

```bash
whoami
crontab -e
```

以下を追加します（`ユーザー名` と `あなたのトピック名` を書き換え）。cron は `~/.zshrc` を読み込まないので、トピック名をこの行に直接書きます。

```
0 15 * * * cd /Users/ユーザー名/buy_the_dip && NTFY_TOPIC="あなたのトピック名" /Users/ユーザー名/buy_the_dip/venv/bin/python3 notify.py >> /Users/ユーザー名/buy_the_dip/notify.log 2>&1
```

## 使っているデータ

- 恐怖強欲指数：alternative.me の公開API（`https://api.alternative.me/fng/`）
- BTC価格：Coincheck の公開API（`https://coincheck.com/api/ticker`）。取得できないときは CoinGecko の公開API
- どちらもAPIキーは不要です。

## 旧版（初版）の自動売買Botについて

`main.py`、`place_market_buy_order.py`、`fetch_cc_balance.py`、`fetch_fgi.py`、`bybit.py` は初版で紹介した、取引所APIキーを使って自動売買するプログラムです。**参考用として残しており、動作は保証しません。** 実際の資金では使わないでください。

## 注意事項

本プログラムは教育目的のサンプルです。投資を推奨するものではありません。通知はあくまで目安で、売買の判断はご自身の責任で行ってください。暗号資産は価格変動が大きく、元本を失うリスクがあります。
