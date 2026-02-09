import pandas as pd
import numpy as np
from typing import List, Tuple, Optional
from dataclasses import dataclass
from enum import IntEnum

# Constants
class Bias(IntEnum):
    BEARISH = -1
    BULLISH = 1

class Leg(IntEnum):
    BEARISH = 0
    BULLISH = 1

@dataclass
class OrderBlock:
    """Represents an Order Block"""
    bar_high: float
    bar_low: float
    bar_time: int  # timestamp
    bias: int  # BULLISH or BEARISH
    bar_index: int = 0

@dataclass
class Pivot:
    """Represents a pivot point (swing point)"""
    current_level: float = np.nan
    last_level: float = np.nan
    crossed: bool = False
    bar_time: int = 0
    bar_index: int = 0

class OrderBlockDetector:
    def __init__(self, 
                 atr_period: int = 200,
                 order_block_filter: str = 'Atr',
                 mitigation_source: str = 'High/Low'):
        
        self.atr_period = atr_period
        self.order_block_filter = order_block_filter
        self.mitigation_source = mitigation_source
        
        # Storage arrays
        self.parsed_highs: List[float] = []
        self.parsed_lows: List[float] = []
        self.highs: List[float] = []
        self.lows: List[float] = []
        self.times: List[int] = []
        
        # Order blocks storage
        self.swing_order_blocks: List[OrderBlock] = []
        self.internal_order_blocks: List[OrderBlock] = []
        
        # Pivots
        self.swing_high = Pivot()
        self.swing_low = Pivot()
        self.internal_high = Pivot()
        self.internal_low = Pivot()
        
    def calculate_atr(self, df: pd.DataFrame, period: int = 200) -> pd.Series:
        """Calculate Average True Range"""
        high = df['high']
        low = df['low']
        close = df['close']
        
        tr1 = high - low
        tr2 = abs(high - close.shift(1))
        tr3 = abs(low - close.shift(1))
        
        tr = pd.concat([tr1, tr2, tr3], axis=1).max(axis=1)
        atr = tr.rolling(window=period).mean()
        
        return atr
    
    def calculate_cumulative_mean_range(self, df: pd.DataFrame) -> pd.Series:
        """Calculate cumulative mean range"""
        high = df['high']
        low = df['low']
        close = df['close'].shift(1)
        
        tr1 = high - low
        tr2 = abs(high - close)
        tr3 = abs(low - close)
        
        tr = pd.concat([tr1, tr2, tr3], axis=1).max(axis=1)
        cumulative_tr = tr.cumsum()
        bar_count = pd.Series(range(1, len(df) + 1), index=df.index)
        
        return cumulative_tr / bar_count
    
    def get_volatility_measure(self, df: pd.DataFrame) -> pd.Series:
        """Get volatility measure based on filter type"""
        if self.order_block_filter == 'Atr':
            return self.calculate_atr(df, self.atr_period)
        else:
            return self.calculate_cumulative_mean_range(df)
    
    def parse_high_low(self, df: pd.DataFrame) -> Tuple[pd.Series, pd.Series]:
        """Parse highs and lows to filter high volatility bars"""
        volatility_measure = self.get_volatility_measure(df)
        
        high_volatility_bar = (df['high'] - df['low']) >= (2 * volatility_measure)
        
        parsed_high = np.where(high_volatility_bar, df['low'], df['high'])
        parsed_low = np.where(high_volatility_bar, df['high'], df['low'])
        
        return pd.Series(parsed_high, index=df.index), pd.Series(parsed_low, index=df.index)
    
    def get_leg(self, df: pd.DataFrame, size: int = 50) -> pd.Series:
        """Get the value of current leg"""
        leg = pd.Series(0, index=df.index)
        
        for i in range(size, len(df)):
            new_leg_high = df['high'].iloc[i-size] > df['high'].iloc[i-size+1:i+1].max()
            new_leg_low = df['low'].iloc[i-size] < df['low'].iloc[i-size+1:i+1].min()
            
            if new_leg_high:
                leg.iloc[i] = Leg.BEARISH
            elif new_leg_low:
                leg.iloc[i] = Leg.BULLISH
            else:
                leg.iloc[i] = leg.iloc[i-1]
        
        return leg
    
    def store_order_block(self, df: pd.DataFrame, pivot: Pivot, bias: int, internal: bool = False) -> None:
        """Store order block based on pivot"""
        parsed_highs = pd.Series(self.parsed_highs)
        parsed_lows = pd.Series(self.parsed_lows)
        times = pd.Series(self.times)
        
        start_idx = pivot.bar_index
        end_idx = len(self.parsed_highs)
        
        if start_idx >= end_idx or start_idx < 0:
            return
        
        if bias == Bias.BEARISH:
            slice_highs = parsed_highs.iloc[start_idx:end_idx]
            if len(slice_highs) == 0:
                return
            parsed_index = slice_highs.idxmax()
        else:
            slice_lows = parsed_lows.iloc[start_idx:end_idx]
            if len(slice_lows) == 0:
                return
            parsed_index = slice_lows.idxmin()
        
        order_block = OrderBlock(
            bar_high=parsed_highs.iloc[parsed_index],
            bar_low=parsed_lows.iloc[parsed_index],
            bar_time=times.iloc[parsed_index],
            bias=bias,
            bar_index=parsed_index
        )
        
        if internal:
            if len(self.internal_order_blocks) >= 100:
                self.internal_order_blocks.pop()
            self.internal_order_blocks.insert(0, order_block)
        else:
            if len(self.swing_order_blocks) >= 100:
                self.swing_order_blocks.pop()
            self.swing_order_blocks.insert(0, order_block)
    
    def delete_mitigated_order_blocks(self, df: pd.DataFrame, current_idx: int, internal: bool = False) -> List[str]:
        """Delete order blocks that have been mitigated"""
        alerts = []
        order_blocks = self.internal_order_blocks if internal else self.swing_order_blocks
        
        if self.mitigation_source == 'Close':
            bearish_mitigation = df['close'].iloc[current_idx]
            bullish_mitigation = df['close'].iloc[current_idx]
        else:
            bearish_mitigation = df['high'].iloc[current_idx]
            bullish_mitigation = df['low'].iloc[current_idx]
        
        to_remove = []
        for i, ob in enumerate(order_blocks):
            crossed = False
            
            if ob.bias == Bias.BEARISH:
                if bearish_mitigation > ob.bar_high:
                    crossed = True
                    alert_type = 'internal_bearish' if internal else 'swing_bearish'
                    alerts.append(f'{alert_type}_ob_mitigated')
            elif ob.bias == Bias.BULLISH:
                if bullish_mitigation < ob.bar_low:
                    crossed = True
                    alert_type = 'internal_bullish' if internal else 'swing_bullish'
                    alerts.append(f'{alert_type}_ob_mitigated')
            
            if crossed:
                to_remove.append(i)
        
        for idx in reversed(to_remove):
            order_blocks.pop(idx)
        
        return alerts
    
    def detect_order_blocks(self, df: pd.DataFrame, swing_size: int = 50, internal_size: int = 5) -> pd.DataFrame:
        """Main function to detect order blocks"""
        self.parsed_highs = []
        self.parsed_lows = []
        self.highs = []
        self.lows = []
        self.times = []
        self.swing_order_blocks = []
        self.internal_order_blocks = []
        
        parsed_high, parsed_low = self.parse_high_low(df)
        
        self.parsed_highs = parsed_high.tolist()
        self.parsed_lows = parsed_low.tolist()
        self.highs = df['high'].tolist()
        self.lows = df['low'].tolist()
        self.times = df['timestamp'].tolist()
        
        swing_leg = self.get_leg(df, swing_size)
        internal_leg = self.get_leg(df, internal_size)
        
        result = df.copy()
        result['swing_ob_detected'] = False
        result['internal_ob_detected'] = False
        result['swing_ob_bias'] = 0
        result['internal_ob_bias'] = 0
        
        for i in range(max(swing_size, internal_size), len(df)):
            if i >= swing_size and swing_leg.iloc[i] != swing_leg.iloc[i-1]:
                if swing_leg.iloc[i] == Leg.BULLISH:
                    self.swing_low.current_level = df['low'].iloc[i-swing_size]
                    self.swing_low.bar_index = i - swing_size
                    self.swing_low.bar_time = self.times[i-swing_size]
                    self.swing_low.crossed = False
                    
                    self.store_order_block(df, self.swing_low, Bias.BULLISH, internal=False)
                    result.loc[result.index[i], 'swing_ob_detected'] = True
                    result.loc[result.index[i], 'swing_ob_bias'] = Bias.BULLISH
                else:
                    self.swing_high.current_level = df['high'].iloc[i-swing_size]
                    self.swing_high.bar_index = i - swing_size
                    self.swing_high.bar_time = self.times[i-swing_size]
                    self.swing_high.crossed = False
                    
                    self.store_order_block(df, self.swing_high, Bias.BEARISH, internal=False)
                    result.loc[result.index[i], 'swing_ob_detected'] = True
                    result.loc[result.index[i], 'swing_ob_bias'] = Bias.BEARISH
            
            if i >= internal_size and internal_leg.iloc[i] != internal_leg.iloc[i-1]:
                if internal_leg.iloc[i] == Leg.BULLISH:
                    self.internal_low.current_level = df['low'].iloc[i-internal_size]
                    self.internal_low.bar_index = i - internal_size
                    self.internal_low.bar_time = self.times[i-internal_size]
                    self.internal_low.crossed = False
                    
                    self.store_order_block(df, self.internal_low, Bias.BULLISH, internal=True)
                    result.loc[result.index[i], 'internal_ob_detected'] = True
                    result.loc[result.index[i], 'internal_ob_bias'] = Bias.BULLISH
                else:
                    self.internal_high.current_level = df['high'].iloc[i-internal_size]
                    self.internal_high.bar_index = i - internal_size
                    self.internal_high.bar_time = self.times[i-internal_size]
                    self.internal_high.crossed = False
                    
                    self.store_order_block(df, self.internal_high, Bias.BEARISH, internal=True)
                    result.loc[result.index[i], 'internal_ob_detected'] = True
                    result.loc[result.index[i], 'internal_ob_bias'] = Bias.BEARISH
            
            self.delete_mitigated_order_blocks(df, i, internal=False)
            self.delete_mitigated_order_blocks(df, i, internal=True)
        
        return result
    
    def get_active_order_blocks(self, max_swing: int = 5, max_internal: int = 5) -> dict:
        """Get currently active order blocks"""
        return {
            'swing': self.swing_order_blocks[:max_swing],
            'internal': self.internal_order_blocks[:max_internal]
        }
    
    def check_price_in_order_block(self, current_price: float, current_high: float, current_low: float) -> List[dict]:
        """Check if current price is inside any order block"""
        alerts = []
        
        # Check swing order blocks
        for ob in self.swing_order_blocks:
            if current_low <= ob.bar_high and current_high >= ob.bar_low:
                alerts.append({
                    'type': 'swing',
                    'bias': 'bullish' if ob.bias == Bias.BULLISH else 'bearish',
                    'high': ob.bar_high,
                    'low': ob.bar_low,
                    'timestamp': ob.bar_time
                })
        
        # Check internal order blocks
        for ob in self.internal_order_blocks:
            if current_low <= ob.bar_high and current_high >= ob.bar_low:
                alerts.append({
                    'type': 'internal',
                    'bias': 'bullish' if ob.bias == Bias.BULLISH else 'bearish',
                    'high': ob.bar_high,
                    'low': ob.bar_low,
                    'timestamp': ob.bar_time
                })
        
        return alerts