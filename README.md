# Order Block Telegram Alert Bot

Bot untuk monitoring Order Block pada cryptocurrency dan mengirim alert ke Telegram.

## Features

- ✅ Deteksi Swing & Internal Order Blocks
- ✅ Alert real-time ke Telegram
- ✅ Monitoring kontinyu
- ✅ Filter order block yang sudah di-alert
- ✅ Konfigurasi flexible via environment variables

## Setup Lokal

1. Clone repository:
```bash
git clone <your-repo-url>
cd order-block-bot
```

2. Install dependencies:
```bash
pip install -r requirements.txt
```

3. Buat file `.env`:
```env
TELEGRAM_BOT_TOKEN=your_bot_token_here
TELEGRAM_CHAT_ID=your_chat_id_here
TRADING_PAIR=XBTUSD
TIMEFRAME=60
CHECK_INTERVAL=60
SWING_SIZE=50
INTERNAL_SIZE=5
ATR_PERIOD=200
ORDER_BLOCK_FILTER=Atr
MITIGATION_SOURCE=High/Low
ALERT_ON_SWING_OB=true
ALERT_ON_INTERNAL_OB=true
```

4. Run bot:
```bash
python app.py
```

## Deploy ke Fly.io

1. Install Fly CLI:
```bash
curl -L https://fly.io/install.sh | sh
```

2. Login:
```bash
fly auth login
```

3. Launch app:
```bash
fly launch
```

4. Set secrets:
```bash
fly secrets set TELEGRAM_BOT_TOKEN=your_token
fly secrets set TELEGRAM_CHAT_ID=your_chat_id
fly secrets set TRADING_PAIR=XBTUSD
fly secrets set TIMEFRAME=60
fly secrets set CHECK_INTERVAL=60
```

5. Deploy:
```bash
fly deploy
```

6. Check logs:
```bash
fly logs
```

## Mendapatkan Telegram Bot Token

1. Buka [@BotFather](https://t.me/botfather) di Telegram
2. Kirim `/newbot`
3. Ikuti instruksi
4. Copy token yang diberikan

## Mendapatkan Chat ID

1. Kirim pesan ke bot Anda
2. Buka: `https://api.telegram.org/bot<YOUR_BOT_TOKEN>/getUpdates`
3. Cari `"chat":{"id":` dan copy angkanya

## Configuration

| Variable | Default | Description |
|----------|---------|-------------|
| TELEGRAM_BOT_TOKEN | - | Token dari BotFather |
| TELEGRAM_CHAT_ID | - | Chat ID Telegram Anda |
| TRADING_PAIR | XBTUSD | Pair untuk monitoring |
| TIMEFRAME | 60 | Timeframe dalam menit |
| CHECK_INTERVAL | 60 | Interval pengecekan dalam detik |
| SWING_SIZE | 50 | Period untuk swing structure |
| INTERNAL_SIZE | 5 | Period untuk internal structure |
| ALERT_ON_SWING_OB | true | Alert untuk swing OB |
| ALERT_ON_INTERNAL_OB | true | Alert untuk internal OB |

## License

MIT