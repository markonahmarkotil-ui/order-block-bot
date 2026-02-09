import os
from dotenv import load_dotenv

load_dotenv()

# Telegram Bot Configuration
TELEGRAM_BOT_TOKEN = os.getenv('TELEGRAM_BOT_TOKEN')
TELEGRAM_CHAT_ID = os.getenv('TELEGRAM_CHAT_ID')

# Trading Configuration
TRADING_PAIR = os.getenv('TRADING_PAIR', 'XBTUSD')
TIMEFRAME = int(os.getenv('TIMEFRAME', 60))  # in minutes
CHECK_INTERVAL = int(os.getenv('CHECK_INTERVAL', 60))  # in seconds

# Order Block Configuration
SWING_SIZE = int(os.getenv('SWING_SIZE', 50))
INTERNAL_SIZE = int(os.getenv('INTERNAL_SIZE', 5))
ATR_PERIOD = int(os.getenv('ATR_PERIOD', 200))
ORDER_BLOCK_FILTER = os.getenv('ORDER_BLOCK_FILTER', 'Atr')
MITIGATION_SOURCE = os.getenv('MITIGATION_SOURCE', 'High/Low')

# Alert Configuration
ALERT_ON_SWING_OB = os.getenv('ALERT_ON_SWING_OB', 'true').lower() == 'true'
ALERT_ON_INTERNAL_OB = os.getenv('ALERT_ON_INTERNAL_OB', 'true').lower() == 'true'