import requests
import pandas as pd
import time
from datetime import datetime
from order_block_detector import OrderBlockDetector, Bias
import config
import logging

# Setup logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

class TelegramNotifier:
    def __init__(self, bot_token: str, chat_id: str):
        self.bot_token = bot_token
        self.chat_id = chat_id
        self.base_url = f"https://api.telegram.org/bot{bot_token}"
    
    def send_message(self, message: str, parse_mode: str = 'HTML'):
        """Send message to Telegram"""
        url = f"{self.base_url}/sendMessage"
        payload = {
            'chat_id': self.chat_id,
            'text': message,
            'parse_mode': parse_mode
        }
        
        try:
            response = requests.post(url, json=payload)
            response.raise_for_status()
            logger.info("Message sent to Telegram successfully")
            return True
        except Exception as e:
            logger.error(f"Failed to send Telegram message: {e}")
            return False

class KrakenDataFetcher:
    @staticmethod
    def fetch_ohlc(pair: str = 'XBTUSD', interval: int = 60, since: int = None) -> pd.DataFrame:
        """Fetch OHLC data from Kraken API"""
        url = 'https://api.kraken.com/0/public/OHLC'
        
        params = {
            'pair': pair,
            'interval': interval
        }
        
        if since:
            params['since'] = since
        
        try:
            response = requests.get(url, params=params, timeout=10)
            response.raise_for_status()
            
            data = response.json()
            
            if data['error']:
                raise Exception(f"Kraken API error: {data['error']}")
            
            pair_key = list(data['result'].keys())[0]
            ohlc_data = data['result'][pair_key]
            
            df = pd.DataFrame(ohlc_data, columns=[
                'timestamp', 'open', 'high', 'low', 'close', 'vwap', 'volume', 'count'
            ])
            
            df['timestamp'] = df['timestamp'].astype(int)
            df['open'] = df['open'].astype(float)
            df['high'] = df['high'].astype(float)
            df['low'] = df['low'].astype(float)
            df['close'] = df['close'].astype(float)
            df['volume'] = df['volume'].astype(float)
            df['datetime'] = pd.to_datetime(df['timestamp'], unit='s')
            
            return df
        except Exception as e:
            logger.error(f"Error fetching Kraken data: {e}")
            return None
    
    @staticmethod
    def fetch_multiple_pages(pair: str = 'XBTUSD', interval: int = 60, days: int = 30) -> pd.DataFrame:
        """Fetch multiple pages of data"""
        all_data = []
        since = None
        
        candles_per_day = (24 * 60) / interval
        total_candles_needed = int(candles_per_day * days)
        requests_needed = (total_candles_needed // 720) + 1
        
        for i in range(requests_needed):
            df = KrakenDataFetcher.fetch_ohlc(pair, interval, since)
            if df is not None:
                all_data.append(df)
                since = df['timestamp'].iloc[-1]
                time.sleep(1)  # Rate limiting
        
        if not all_data:
            return None
        
        combined_df = pd.concat(all_data, ignore_index=True)
        combined_df = combined_df.drop_duplicates(subset=['timestamp'], keep='first')
        combined_df = combined_df.sort_values('timestamp').reset_index(drop=True)
        
        return combined_df

class OrderBlockMonitor:
    def __init__(self):
        self.detector = OrderBlockDetector(
            atr_period=config.ATR_PERIOD,
            order_block_filter=config.ORDER_BLOCK_FILTER,
            mitigation_source=config.MITIGATION_SOURCE
        )
        self.notifier = TelegramNotifier(config.TELEGRAM_BOT_TOKEN, config.TELEGRAM_CHAT_ID)
        self.data_fetcher = KrakenDataFetcher()
        self.last_alerted_obs = set()  # Track already alerted OBs
        
    def format_alert_message(self, alerts: list, current_price: float, timestamp: datetime) -> str:
        """Format alert message for Telegram"""
        message = f"🚨 <b>ORDER BLOCK ALERT</b> 🚨\n\n"
        message += f"💰 <b>Pair:</b> {config.TRADING_PAIR}\n"
        message += f"💵 <b>Current Price:</b> ${current_price:,.2f}\n"
        message += f"⏰ <b>Time:</b> {timestamp.strftime('%Y-%m-%d %H:%M:%S UTC')}\n\n"
        
        for alert in alerts:
            ob_type = "🔷 Swing" if alert['type'] == 'swing' else "🔹 Internal"
            bias_emoji = "🟢" if alert['bias'] == 'bullish' else "🔴"
            bias_text = alert['bias'].upper()
            
            ob_time = datetime.fromtimestamp(alert['timestamp'])
            
            message += f"{ob_type} {bias_emoji} <b>{bias_text}</b> Order Block\n"
            message += f"  ├ High: ${alert['high']:,.2f}\n"
            message += f"  ├ Low: ${alert['low']:,.2f}\n"
            message += f"  ├ Range: ${alert['high'] - alert['low']:,.2f}\n"
            message += f"  └ Created: {ob_time.strftime('%Y-%m-%d %H:%M')}\n\n"
        
        return message
    
    def create_ob_key(self, alert: dict) -> str:
        """Create unique key for order block"""
        return f"{alert['type']}_{alert['bias']}_{alert['timestamp']}"
    
    def check_and_alert(self):
        """Main monitoring loop"""
        logger.info("Fetching initial data...")
        
        # Fetch historical data
        df = self.data_fetcher.fetch_multiple_pages(
            pair=config.TRADING_PAIR,
            interval=config.TIMEFRAME,
            days=30
        )
        
        if df is None or len(df) == 0:
            logger.error("Failed to fetch initial data")
            return
        
        logger.info(f"Fetched {len(df)} candles")
        
        # Detect order blocks
        logger.info("Detecting order blocks...")
        self.detector.detect_order_blocks(
            df,
            swing_size=config.SWING_SIZE,
            internal_size=config.INTERNAL_SIZE
        )
        
        # Get active order blocks
        active_obs = self.detector.get_active_order_blocks(max_swing=10, max_internal=10)
        logger.info(f"Active Swing OBs: {len(active_obs['swing'])}, Active Internal OBs: {len(active_obs['internal'])}")
        
        # Get current price
        current_candle = df.iloc[-1]
        current_price = current_candle['close']
        current_high = current_candle['high']
        current_low = current_candle['low']
        current_time = current_candle['datetime']
        
        # Check if price is in any order block
        alerts = self.detector.check_price_in_order_block(current_price, current_high, current_low)
        
        # Filter out already alerted OBs and based on config
        new_alerts = []
        for alert in alerts:
            ob_key = self.create_ob_key(alert)
            
            # Check if already alerted
            if ob_key in self.last_alerted_obs:
                continue
            
            # Check config filters
            if alert['type'] == 'swing' and not config.ALERT_ON_SWING_OB:
                continue
            if alert['type'] == 'internal' and not config.ALERT_ON_INTERNAL_OB:
                continue
            
            new_alerts.append(alert)
            self.last_alerted_obs.add(ob_key)
        
        # Send alerts
        if new_alerts:
            message = self.format_alert_message(new_alerts, current_price, current_time)
            self.notifier.send_message(message)
            logger.info(f"Sent alert for {len(new_alerts)} order block(s)")
        else:
            logger.info("No new order blocks entered")
        
        # Clean up old alerted OBs (keep last 100)
        if len(self.last_alerted_obs) > 100:
            self.last_alerted_obs = set(list(self.last_alerted_obs)[-100:])
    
    def run(self):
        """Run continuous monitoring"""
        logger.info("Starting Order Block Monitor...")
        logger.info(f"Pair: {config.TRADING_PAIR}, Timeframe: {config.TIMEFRAME}m")
        logger.info(f"Check interval: {config.CHECK_INTERVAL}s")
        
        # Send startup message
        self.notifier.send_message(
            f"🤖 <b>Order Block Monitor Started</b>\n\n"
            f"📊 Pair: {config.TRADING_PAIR}\n"
            f"⏱ Timeframe: {config.TIMEFRAME}m\n"
            f"🔄 Check Interval: {config.CHECK_INTERVAL}s\n\n"
            f"Monitoring for order block entries..."
        )
        
        while True:
            try:
                self.check_and_alert()
                logger.info(f"Waiting {config.CHECK_INTERVAL} seconds until next check...")
                time.sleep(config.CHECK_INTERVAL)
            except KeyboardInterrupt:
                logger.info("Shutting down...")
                self.notifier.send_message("🛑 <b>Order Block Monitor Stopped</b>")
                break
            except Exception as e:
                logger.error(f"Error in monitoring loop: {e}")
                time.sleep(config.CHECK_INTERVAL)

if __name__ == "__main__":
    monitor = OrderBlockMonitor()
    monitor.run()