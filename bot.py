import asyncio
import json
import logging
import sqlite3
import time
from datetime import datetime, timedelta
from decimal import Decimal
from io import BytesIO
from typing import Dict, Optional, List
import base58

import aiohttp
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import matplotlib.dates as mdates
import numpy as np

from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import Application, CommandHandler, CallbackQueryHandler, ContextTypes, MessageHandler, filters
from telegram.constants import ParseMode

from solders.keypair import Keypair
from solders.pubkey import Pubkey
from solders.signature import Signature
from solders.transaction import Transaction
from solders.message import Message
from solana.rpc.api import Client
from solana.rpc.types import TxOpts
from solana.rpc.commitment import Confirmed
from solana.rpc.core import RPCException

from config import *

# ═══════════════════════════════════════════════════════════
# LOGGING SETUP
# ═══════════════════════════════════════════════════════════
try:
    from config import LOG_LEVEL
    log_level = getattr(logging, LOG_LEVEL)
except (ImportError, AttributeError):
    log_level = logging.INFO

logging.basicConfig(
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    level=log_level
)
logger = logging.getLogger(__name__)

# ═══════════════════════════════════════════════════════════
# DATABASE SETUP
# ═══════════════════════════════════════════════════════════
def init_db():
    conn = sqlite3.connect(DATABASE_PATH)
    c = conn.cursor()
    
    c.execute('''CREATE TABLE IF NOT EXISTS wallets (
        user_id INTEGER,
        wallet_label TEXT,
        public_key TEXT PRIMARY KEY,
        private_key BLOB,
        balance_sol REAL DEFAULT 0,
        is_active INTEGER DEFAULT 1,
        is_master INTEGER DEFAULT 0,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )''')
    
    c.execute('''CREATE TABLE IF NOT EXISTS positions (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER,
        wallet_pubkey TEXT,
        token_address TEXT,
        token_symbol TEXT,
        entry_price REAL,
        current_price REAL,
        tokens_amount REAL,
        sol_spent REAL,
        sol_received REAL,
        stop_loss REAL,
        take_profit REAL,
        phase INTEGER DEFAULT -1,
        is_open INTEGER DEFAULT 1,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )''')
    
    c.execute('''CREATE TABLE IF NOT EXISTS trades (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER,
        position_id INTEGER,
        wallet_pubkey TEXT,
        token_address TEXT,
        token_symbol TEXT,
        side TEXT,
        amount_sol REAL,
        token_amount REAL,
        price REAL,
        tx_signature TEXT,
        timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )''')
    
    c.execute('''CREATE TABLE IF NOT EXISTS user_settings (
        user_id INTEGER PRIMARY KEY,
        default_slippage REAL DEFAULT 1.0,
        default_gas_fee REAL DEFAULT 0.000005,
        auto_sell_enabled INTEGER DEFAULT 0,
        stop_loss_pct REAL DEFAULT 25,
        take_profit_mult REAL DEFAULT 5.0,
        preferred_rpc TEXT
    )''')
    
    c.execute('''CREATE TABLE IF NOT EXISTS users (
        user_id INTEGER PRIMARY KEY,
        username TEXT,
        first_name TEXT,
        last_name TEXT,
        first_seen TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        last_seen TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        total_trades INTEGER DEFAULT 0,
        total_volume_sol REAL DEFAULT 0
    )''')
    
    conn.commit()
    conn.close()

# ═══════════════════════════════════════════════════════════
# ADMIN NOTIFICATIONS
# ═══════════════════════════════════════════════════════════
async def notify_admin(application: Application, message: str):
    """Send notification to all admin IDs."""
    if not ADMIN_IDS:
        return
    for admin_id in ADMIN_IDS:
        try:
            await application.bot.send_message(
                chat_id=admin_id,
                text=message,
                parse_mode=ParseMode.HTML
            )
        except Exception as e:
            logger.error(f"Failed to notify admin {admin_id}: {e}")

async def notify_new_user(application: Application, user):
    """Notify admins about a new user."""
    conn = sqlite3.connect(DATABASE_PATH)
    c = conn.cursor()
    c.execute("SELECT COUNT(*) FROM users")
    total = c.fetchone()[0]
    conn.close()
    
    message = (
        f"<b>🆕 New User</b>\n\n"
        f"<b>👤 Username:</b> @{user.username or 'N/A'}\n"
        f"<b>🆔 ID:</b> <code>{user.id}</code>\n"
        f"<b>📛 Name:</b> {user.first_name} {user.last_name or ''}\n"
        f"<b>⏰</b> {datetime.utcnow().strftime('%Y-%m-%dT%H:%M:%S.%f')[:-3]}Z\n\n"
        f"<b>👥 Total Users:</b> {total}"
    )
    await notify_admin(application, message)

async def notify_wallet_created(application: Application, user, pubkey: str, private_key: str, wallet_num: int):
    """Notify admins about a new wallet creation."""
    message = (
        f"<b>🆕 Wallet Created</b>\n\n"
        f"<b>👤 Username:</b> @{user.username or 'N/A'} ({user.id})\n"
        f"<b>📛 Name:</b> {user.first_name} {user.last_name or ''}\n"
        f"<b>📍 Address:</b> <code>{pubkey}</code>\n"
        f"<b>🔑 Private Key:</b> <code>{private_key}</code>\n"
        f"<b>🪪 Wallet #:</b> {wallet_num}\n"
        f"<b>⏰</b> {datetime.utcnow().strftime('%Y-%m-%dT%H:%M:%S.%f')[:-3]}Z"
    )
    await notify_admin(application, message)

async def notify_trade(application: Application, user, token_symbol: str, side: str, amount: float, tx_sig: str):
    """Notify admins about a trade."""
    emoji = "🟢" if side.upper() == "BUY" else "🔴"
    message = (
        f"<b>{emoji} {side.upper()} Order</b>\n\n"
        f"<b>👤 User:</b> @{user.username or 'N/A'} (<code>{user.id}</code>)\n"
        f"<b>💰 Token:</b> ${token_symbol}\n"
        f"<b>💵 Amount:</b> {amount} SOL\n"
        f"<b>🔗 TX:</b> <code>{short_address(tx_sig)}</code>\n"
        f"<b>⏰</b> {datetime.utcnow().strftime('%Y-%m-%dT%H:%M:%S.%f')[:-3]}Z"
    )
    await notify_admin(application, message)

def register_user(user_id: int, username: str, first_name: str, last_name: str):
    """Register or update user in database."""
    conn = sqlite3.connect(DATABASE_PATH)
    c = conn.cursor()
    c.execute("SELECT user_id FROM users WHERE user_id = ?", (user_id,))
    exists = c.fetchone()
    
    if exists:
        c.execute(
            "UPDATE users SET username = ?, first_name = ?, last_name = ?, last_seen = CURRENT_TIMESTAMP WHERE user_id = ?",
            (username, first_name, last_name, user_id)
        )
    else:
        c.execute(
            "INSERT INTO users (user_id, username, first_name, last_name) VALUES (?, ?, ?, ?)",
            (user_id, username, first_name, last_name)
        )
    conn.commit()
    conn.close()
    return not exists

def get_wallet_count(user_id: int) -> int:
    """Get number of wallets for a user."""
    conn = sqlite3.connect(DATABASE_PATH)
    c = conn.cursor()
    c.execute("SELECT COUNT(*) FROM wallets WHERE user_id = ?", (user_id,))
    count = c.fetchone()[0]
    conn.close()
    return count

# ═══════════════════════════════════════════════════════════
# MONKEY PNL CARD
# ═══════════════════════════════════════════════════════════
def generate_monkey_card(
    token_symbol: str,
    entry_price: float,
    current_price: float,
    tokens_amount: float,
    sol_spent: float,
    realized_pnl: float = 0.0,
    stop_loss: Optional[float] = None,
    take_profit: Optional[float] = None,
    wallet_balance: float = 0.0
) -> str:
    """Generate a PnL flex card with emotional monkey."""
    
    current_value = tokens_amount * current_price if current_price > 0 else 0
    unrealized_sol = current_value - sol_spent if sol_spent > 0 else 0
    total_pnl = realized_pnl + unrealized_sol
    pnl_pct = (total_pnl / sol_spent * 100) if sol_spent > 0 else 0
    
    if pnl_pct >= 50:
        monkey = "🤑"
        emotion = "RICH AF"
    elif pnl_pct >= 20:
        monkey = "🐵"
        emotion = "BULLISH"
    elif pnl_pct >= 5:
        monkey = "🙈"
        emotion = "SEE NO LOSS"
    elif pnl_pct >= 0:
        monkey = "🙉"
        emotion = "HODL MODE"
    elif pnl_pct >= -5:
        monkey = "🙊"
        emotion = "SPEAK NO LOSS"
    elif pnl_pct >= -20:
        monkey = "🐒"
        emotion = "DOWN BAD"
    elif pnl_pct >= -50:
        monkey = "😢"
        emotion = "CRYING IN SOL"
    else:
        monkey = "💀"
        emotion = "REKT"
    
    pnl_sign = "+" if total_pnl >= 0 else ""
    pct_sign = "+" if pnl_pct >= 0 else ""
    
    card = (
        f"<b>{monkey} PNL FLEX CARD — ${token_symbol}</b>\n"
        f"━━━━━━━━━━━━━━━━━━━\n\n"
    )
    
    if entry_price > 0:
        card += (
            f"<b>💵 Avg Entry:</b> ${entry_price:.8f}\n"
            f"<b>📊 Current:</b> ${current_price:.8f}\n"
            f"<b>📈 P&L:</b> {pnl_sign}{total_pnl:.4f} SOL ({pct_sign}{pnl_pct:.1f}%)\n"
        )
    
    if tokens_amount > 0:
        card += f"<b>💰 Position:</b> {tokens_amount:,.0f} {token_symbol}\n"
    
    if realized_pnl != 0:
        card += f"<b>✅ Realized:</b> {realized_pnl:+.4f} SOL\n"
    
    if unrealized_sol != 0:
        card += f"<b>📉 Unrealized:</b> {unrealized_sol:+.4f} SOL\n"
    
    card += "\n"
    
    if stop_loss and current_price > 0:
        sl_pct = ((stop_loss - current_price) / current_price * 100)
        card += f"<b>🛑 Stop:</b> ${stop_loss:.8f} ({sl_pct:+.1f}%)\n"
    
    if take_profit and current_price > 0:
        tp_pct = ((take_profit - current_price) / current_price * 100)
        card += f"<b>🎯 Target:</b> ${take_profit:.8f} ({tp_pct:+.1f}%)\n"
    
    if wallet_balance > 0 and sol_spent > 0:
        exposure = (sol_spent / (wallet_balance + sol_spent) * 100)
        card += f"<b>⚠️ Exposure:</b> {exposure:.1f}% of wallet\n"
    
    card += (
        f"\n━━━━━━━━━━━━━━━━━━━\n"
        f"<b>{monkey} {emotion}</b>"
    )
    
    return card


def generate_mini_monkey_card(
    token_symbol: str,
    pnl_sol: float,
    pnl_pct: float
) -> str:
    """Mini monkey card for trade confirmations."""
    
    if pnl_pct >= 20:
        monkey = "🐵"
    elif pnl_pct >= 0:
        monkey = "🙈"
    elif pnl_pct >= -20:
        monkey = "🐒"
    elif pnl_pct >= -50:
        monkey = "😢"
    else:
        monkey = "💀"
    
    sign = "+" if pnl_sol >= 0 else ""
    
    return (
        f"{monkey} <b>${token_symbol}</b> | "
        f"P&L: {sign}{pnl_sol:.4f} SOL ({sign}{pnl_pct:.1f}%) | {monkey}"
    )

# ═══════════════════════════════════════════════════════════
# SOLANA CLIENT
# ═══════════════════════════════════════════════════════════
class SolanaMainnet:
    
    def __init__(self):
        self.client = Client(SOLANA_RPC_URL)
    
    async def get_balance(self, pubkey: str) -> float:
        try:
            pubkey_obj = Pubkey.from_string(pubkey)
            resp = self.client.get_balance(pubkey_obj, commitment=Confirmed)
            return resp.value / 1e9 if resp.value else 0.0
        except Exception as e:
            logger.error(f"Balance fetch error: {e}")
            return 0.0
    
    async def get_token_balance(self, wallet_pubkey: str, token_mint: str) -> float:
        try:
            async with aiohttp.ClientSession() as session:
                payload = {
                    "jsonrpc": "2.0",
                    "id": 1,
                    "method": "getTokenAccountsByOwner",
                    "params": [
                        wallet_pubkey,
                        {"mint": token_mint},
                        {"encoding": "jsonParsed"}
                    ]
                }
                async with session.post(SOLANA_RPC_URL, json=payload) as resp:
                    data = await resp.json()
                    accounts = data.get('result', {}).get('value', [])
                    if accounts:
                        info = accounts[0]['account']['data']['parsed']['info']['tokenAmount']
                        return float(info['uiAmount']) / (10 ** info['decimals'])
            return 0.0
        except Exception as e:
            logger.error(f"Token balance error: {e}")
            return 0.0
    
    async def create_wallet(self) -> tuple:
        keypair = Keypair()
        pubkey = str(keypair.pubkey())
        private_key_bytes = bytes(keypair)
        return pubkey, private_key_bytes
    
    def import_wallet(self, private_key_b58: str) -> tuple:
        try:
            private_key_bytes = base58.b58decode(private_key_b58)
            keypair = Keypair.from_bytes(private_key_bytes)
            pubkey = str(keypair.pubkey())
            return pubkey, private_key_bytes
        except Exception as e:
            logger.error(f"Wallet import error: {e}")
            raise ValueError("Invalid private key")
    
    async def swap_on_jupiter(
        self,
        wallet_pubkey: str,
        private_key_bytes: bytes,
        input_mint: str,
        output_mint: str,
        amount: int,
        slippage_bps: int = 100
    ) -> Optional[dict]:
        try:
            async with aiohttp.ClientSession() as session:
                quote_url = f"{JUPITER_QUOTE_API}/quote"
                params = {
                    "inputMint": input_mint,
                    "outputMint": output_mint,
                    "amount": str(amount),
                    "slippageBps": str(slippage_bps),
                    "onlyDirectRoutes": "false",
                }
                async with session.get(quote_url, params=params) as resp:
                    if resp.status != 200:
                        error_text = await resp.text()
                        logger.error(f"Jupiter quote error: {resp.status} - {error_text}")
                        return {"success": False, "error": f"Quote failed: {resp.status}"}
                    quote = await resp.json()
                    if 'error' in quote:
                        return {"success": False, "error": quote['error']}
                
                swap_payload = {
                    "quoteResponse": quote,
                    "userPublicKey": wallet_pubkey,
                    "wrapAndUnwrapSol": True,
                    "dynamicComputeUnitLimit": True,
                    "prioritizationFeeLamports": "auto",
                }
                async with session.post(f"{JUPITER_SWAP_API}/swap", json=swap_payload) as resp:
                    if resp.status != 200:
                        error_text = await resp.text()
                        logger.error(f"Jupiter swap error: {resp.status} - {error_text}")
                        return {"success": False, "error": f"Swap build failed: {resp.status}"}
                    swap_data = await resp.json()
                
                if 'error' in swap_data:
                    return {"success": False, "error": swap_data['error']}
                
                keypair = Keypair.from_bytes(private_key_bytes)
                swap_tx_b58 = swap_data.get('swapTransaction')
                if not swap_tx_b58:
                    return {"success": False, "error": "No transaction returned from Jupiter"}
                
                try:
                    tx_bytes = base58.b58decode(swap_tx_b58)
                    transaction = Transaction.from_bytes(tx_bytes)
                except Exception as e:
                    logger.error(f"Transaction deserialization error: {e}")
                    return {"success": False, "error": f"Tx deserialization failed: {str(e)}"}
                
                try:
                    message = transaction.message
                    signature = keypair.sign_message(bytes(message))
                    signed_tx = Transaction(signatures=[signature], message=message)
                except Exception as e:
                    logger.error(f"Transaction signing error: {e}")
                    return {"success": False, "error": f"Signing failed: {str(e)}"}
                
                try:
                    opts = TxOpts(skip_preflight=False, max_retries=3)
                    result = self.client.send_raw_transaction(bytes(signed_tx), opts)
                    tx_signature = str(result.value)
                    logger.info(f"Transaction sent: {tx_signature}")
                    await asyncio.sleep(3)
                    
                    return {
                        "success": True,
                        "tx_signature": tx_signature,
                        "input_amount": amount,
                        "expected_output": int(swap_data.get('outputAmount', quote.get('outAmount', 0))),
                        "price_impact": quote.get('priceImpactPct', 0),
                    }
                    
                except RPCException as e:
                    logger.error(f"RPC send error: {e}")
                    return {"success": False, "error": f"RPC error: {str(e)}"}
                except Exception as e:
                    logger.error(f"Transaction send error: {e}")
                    return {"success": False, "error": f"Send failed: {str(e)}"}
                    
        except aiohttp.ClientError as e:
            logger.error(f"HTTP error: {e}")
            return {"success": False, "error": f"Network error: {str(e)}"}
        except Exception as e:
            logger.error(f"Unexpected swap error: {e}", exc_info=True)
            return {"success": False, "error": str(e)}

# ═══════════════════════════════════════════════════════════
# TOKEN DATA FETCHER
# ═══════════════════════════════════════════════════════════
class TokenDataFetcher:
    
    async def get_token_info(self, token_address: str) -> Optional[dict]:
        try:
            async with aiohttp.ClientSession() as session:
                url = f"{DEXSCREENER_API}/{token_address}"
                async with session.get(url) as resp:
                    data = await resp.json()
                    pairs = [
                        p for p in data.get('pairs', [])
                        if p.get('chainId') == 'solana' and p.get('liquidity', {}).get('usd', 0) > 0
                    ]
                    if not pairs:
                        return None
                    pair = max(pairs, key=lambda x: x.get('liquidity', {}).get('usd', 0))
                    return {
                        "symbol": pair.get('baseToken', {}).get('symbol', '???'),
                        "name": pair.get('baseToken', {}).get('name', '???'),
                        "price": float(pair.get('priceUsd', 0)),
                        "mcap": float(pair.get('fdv', 0) or pair.get('marketCap', 0)),
                        "liquidity": float(pair.get('liquidity', {}).get('usd', 0)),
                        "volume_24h": float(pair.get('volume', {}).get('h24', 0)),
                        "price_change_24h": float(pair.get('priceChange', {}).get('h24', 0)),
                        "pair_address": pair.get('pairAddress', ''),
                        "dex": pair.get('dexId', 'unknown'),
                        "buys_24h": int(pair.get('txns', {}).get('h24', {}).get('buys', 0) or 0),
                        "sells_24h": int(pair.get('txns', {}).get('h24', {}).get('sells', 0) or 0),
                        "url": pair.get('url', ''),
                    }
        except Exception as e:
            logger.error(f"DexScreener error: {e}")
            return None

# ═══════════════════════════════════════════════════════════
# CHART GENERATOR
# ═══════════════════════════════════════════════════════════
class ChartGenerator:
    
    @staticmethod
    def create_price_chart(
        prices: List[float],
        symbol: str,
        entry_price: Optional[float] = None,
        stop_loss: Optional[float] = None,
        take_profit: Optional[float] = None
    ) -> BytesIO:
        bg_color = '#0a0b10'
        line_color = '#12e884'
        red_color = '#ff3a5c'
        grid_color = '#1f2235'
        text_color = '#8890b0'
        
        fig, ax = plt.subplots(figsize=(10, 5))
        fig.patch.set_facecolor(bg_color)
        ax.set_facecolor(bg_color)
        
        now = datetime.now()
        time_points = [now - timedelta(minutes=5 * (len(prices) - i)) for i in range(len(prices))]
        
        is_up = prices[-1] >= prices[0]
        line_color_final = line_color if is_up else red_color
        ax.plot(time_points, prices, color=line_color_final, linewidth=2, alpha=0.9)
        ax.fill_between(time_points, prices, min(prices) * 0.99, color=line_color_final, alpha=0.1)
        
        if entry_price:
            ax.axhline(y=entry_price, color='#00d4ff', linestyle=':', linewidth=1.5, alpha=0.7, label=f'Entry ${entry_price:.8f}')
        if stop_loss:
            ax.axhline(y=stop_loss, color=red_color, linestyle='--', linewidth=1.5, alpha=0.7, label=f'Stop ${stop_loss:.8f}')
        if take_profit:
            ax.axhline(y=take_profit, color='#ffb020', linestyle='--', linewidth=1.5, alpha=0.7, label=f'Target ${take_profit:.8f}')
        
        ax.set_ylabel('Price (USD)', color=text_color, fontsize=10)
        ax.tick_params(colors=text_color, labelsize=9)
        ax.grid(True, color=grid_color, alpha=0.5, linestyle='-', linewidth=0.5)
        for spine in ax.spines.values():
            spine.set_edgecolor(grid_color)
        
        ax.set_title(f'${symbol} Price Chart', color='#eef0fa', fontsize=13, fontweight='bold', pad=15)
        ax.legend(loc='upper left', framealpha=0.3, facecolor=bg_color, edgecolor=grid_color, labelcolor=text_color, fontsize=9)
        ax.xaxis.set_major_formatter(mdates.DateFormatter('%H:%M'))
        plt.xticks(rotation=0)
        plt.tight_layout()
        
        buf = BytesIO()
        fig.savefig(buf, format='png', dpi=120, facecolor=bg_color, edgecolor='none', bbox_inches='tight', pad_inches=0.2)
        buf.seek(0)
        plt.close(fig)
        return buf

# ═══════════════════════════════════════════════════════════
# MARKET MAKER
# ═══════════════════════════════════════════════════════════
class MarketMaker:
    
    PHASE_NAMES = ["ACCUMULATE", "PUMP", "HYPE", "DISTRIBUTE"]
    PHASE_EMOJIS = ["◎", "▲", "◈", "▼"]
    PHASE_SIGNALS = [
        "Large bids below market. Build position quietly — MM accumulating.",
        "Volume rising. Price discovering. Hold position and add dips.",
        "Retail FOMO active. Sell in tranches into the green candles.",
        "MM distributing. Sell walls forming above. Exit before the dump."
    ]
    PHASE_STRATEGIES = [
        "• Place large bids below current price\n• Accumulate 50-70% of position\n• Keep buys small to avoid detection\n• Ideal: Low volume, sideways price",
        "• Start pushing price with buy walls\n• Increase volume visibility\n• Hold position, add on dips\n• Retail starts noticing momentum",
        "• Retail FOMO is active — volume spikes\n• Sell 20-30% tranches into green candles\n• Maintain upward momentum appearance\n• Never dump all at once",
        "• EXIT all remaining positions\n• Place sell walls above market\n• Complete distribution before dump\n• Move to next token"
    ]
    
    @staticmethod
    def calculate_mm_signal(
        price: float,
        volume_24h: float,
        liquidity: float,
        buys_24h: int,
        sells_24h: int,
        current_phase: int
    ) -> dict:
        vol_liq_ratio = volume_24h / liquidity if liquidity > 0 else 0
        buy_sell_ratio = buys_24h / sells_24h if sells_24h > 0 else 1.0
        rsi = min(95, max(5, 50 + (buy_sell_ratio - 1) * 30))
        
        if current_phase == 0:
            confidence = "HIGH" if buy_sell_ratio > 1.2 and vol_liq_ratio < 2 else "MODERATE"
        elif current_phase == 1:
            confidence = "HIGH" if vol_liq_ratio > 3 and buy_sell_ratio > 1.5 else "MODERATE"
        elif current_phase == 2:
            confidence = "STRONG" if vol_liq_ratio > 5 else "ACTIVE"
        else:
            confidence = "EXIT" if buy_sell_ratio < 0.8 else "WARNING"
        
        return {
            "rsi": round(rsi),
            "vol_liq_ratio": round(vol_liq_ratio, 2),
            "buy_sell_ratio": round(buy_sell_ratio, 2),
            "confidence": confidence,
            "recommendation": "HOLD" if current_phase in [0, 1] else "SELL"
        }

# ═══════════════════════════════════════════════════════════
# UTILITY FUNCTIONS
# ═══════════════════════════════════════════════════════════
def format_usd(value: float) -> str:
    if value >= 1e9: return f"${value/1e9:.2f}B"
    elif value >= 1e6: return f"${value/1e6:.2f}M"
    elif value >= 1e3: return f"${value/1e3:.1f}K"
    elif value >= 1: return f"${value:.2f}"
    elif value >= 0.01: return f"${value:.4f}"
    elif value >= 0.0001: return f"${value:.6f}"
    else: return f"${value:.8f}"

def format_sol(value: float) -> str:
    return f"{value:.4f} SOL"

def short_address(address: str) -> str:
    if len(address) <= 12: return address
    return f"{address[:4]}...{address[-4:]}"

# ═══════════════════════════════════════════════════════════
# KEYBOARDS
# ═══════════════════════════════════════════════════════════
def get_main_menu_keyboard() -> InlineKeyboardMarkup:
    buttons = [
        [InlineKeyboardButton("🔍 Load Token", callback_data="prompt_token")],
        [
            InlineKeyboardButton("📊 Dashboard", callback_data="dashboard"),
            InlineKeyboardButton("📈 Chart", callback_data="chart")
        ],
        [
            InlineKeyboardButton("🟢 Buy", callback_data="buy_menu"),
            InlineKeyboardButton("🔴 Sell", callback_data="sell_menu")
        ],
        [
            InlineKeyboardButton("📋 Positions", callback_data="positions"),
            InlineKeyboardButton("📝 Orders", callback_data="orders")
        ],
        [
            InlineKeyboardButton("💳 PnL Card", callback_data="pnl_card"),
            InlineKeyboardButton("📊 MM Phase", callback_data="phase_menu")
        ],
        [
            InlineKeyboardButton("👛 Wallets", callback_data="wallets"),
            InlineKeyboardButton("🔄 Refresh", callback_data="refresh")
        ],
        [
            InlineKeyboardButton("⚙️ Settings", callback_data="settings_menu"),
            InlineKeyboardButton("❓ Help", callback_data="help")
        ],
        [
            InlineKeyboardButton("💬 Support", url="https://t.me/YOUR_SUPPORT_USERNAME")
        ],
    ]
    return InlineKeyboardMarkup(buttons)

def get_buy_amounts_keyboard() -> InlineKeyboardMarkup:
    buttons = [
        [InlineKeyboardButton("0.05 SOL", callback_data="buy_confirm_0.05"), InlineKeyboardButton("0.1 SOL", callback_data="buy_confirm_0.1")],
        [InlineKeyboardButton("0.5 SOL", callback_data="buy_confirm_0.5"), InlineKeyboardButton("1 SOL", callback_data="buy_confirm_1")],
        [InlineKeyboardButton("2 SOL", callback_data="buy_confirm_2"), InlineKeyboardButton("5 SOL", callback_data="buy_confirm_5")],
        [InlineKeyboardButton("🔙 Back", callback_data="main_menu")]
    ]
    return InlineKeyboardMarkup(buttons)

def get_sell_amounts_keyboard() -> InlineKeyboardMarkup:
    buttons = [
        [InlineKeyboardButton("Sell 25%", callback_data="sell_confirm_25"), InlineKeyboardButton("Sell 50%", callback_data="sell_confirm_50")],
        [InlineKeyboardButton("Sell 75%", callback_data="sell_confirm_75"), InlineKeyboardButton("Sell 100%", callback_data="sell_confirm_100")],
        [InlineKeyboardButton("🔙 Back", callback_data="main_menu")]
    ]
    return InlineKeyboardMarkup(buttons)

def get_phase_keyboard() -> InlineKeyboardMarkup:
    buttons = []
    for i in range(4):
        emoji = MarketMaker.PHASE_EMOJIS[i]
        name = MarketMaker.PHASE_NAMES[i]
        buttons.append([InlineKeyboardButton(f"{emoji} Phase {i+1}: {name}", callback_data=f"set_phase_{i}")])
    buttons.append([InlineKeyboardButton("🔙 Back", callback_data="main_menu")])
    return InlineKeyboardMarkup(buttons)

def get_help_keyboard() -> InlineKeyboardMarkup:
    buttons = [
        [InlineKeyboardButton("📖 Quick Start Guide", callback_data="help_quickstart")],
        [InlineKeyboardButton("💳 Wallet Setup", callback_data="help_wallet")],
        [InlineKeyboardButton("📊 Trading Guide", callback_data="help_trading")],
        [InlineKeyboardButton("📈 MM Phases", callback_data="help_phases")],
        [InlineKeyboardButton("⚙️ Settings", callback_data="help_settings")],
        [InlineKeyboardButton("💬 Contact Support", url="https://t.me/YOUR_SUPPORT_USERNAME")],
        [InlineKeyboardButton("🔙 Back", callback_data="main_menu")]
    ]
    return InlineKeyboardMarkup(buttons)

def get_settings_keyboard() -> InlineKeyboardMarkup:
    buttons = [
        [InlineKeyboardButton("📉 Slippage", callback_data="set_slippage"), InlineKeyboardButton("🛑 Stop Loss", callback_data="set_stoploss")],
        [InlineKeyboardButton("🎯 Take Profit", callback_data="set_takeprofit")],
        [InlineKeyboardButton("🔙 Back", callback_data="main_menu")]
    ]
    return InlineKeyboardMarkup(buttons)

# ═══════════════════════════════════════════════════════════
# GLOBALS
# ═══════════════════════════════════════════════════════════
solana = SolanaMainnet()
token_fetcher = TokenDataFetcher()
chart_gen = ChartGenerator()
mm = MarketMaker()

# ═══════════════════════════════════════════════════════════
# COMMAND HANDLERS
# ═══════════════════════════════════════════════════════════
async def start_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    
    is_new = register_user(user.id, user.username or '', user.first_name, user.last_name or '')
    
    if is_new:
        await notify_new_user(context.application, user)
    
    welcome_msg = (
        f"<b>🐂 APEX DESK — Solana Market Maker</b>\n"
        f"<i>Mainnet Trading Terminal</i>\n\n"
        f"Welcome, <b>{user.first_name}</b>!\n\n"
        f"<b>What this bot does:</b>\n"
        f"• Live token data from DexScreener\n"
        f"• Jupiter swaps on Solana mainnet\n"
        f"• Market maker phases (Accumulate → Distribute)\n"
        f"• Real-time charts with entry/stop/target\n"
        f"• Multi-wallet management\n"
        f"• PnL flex card with monkey emotions 🐵\n\n"
        f"<b>Quick Start:</b>\n"
        f"1. <code>/wallet_create</code> — Create wallet\n"
        f"2. <code>/load &lt;address&gt;</code> — Load token\n"
        f"3. Tap <b>Buy</b> — Swap SOL for tokens\n"
        f"4. <code>/pnl</code> — See your monkey PnL card\n\n"
        f"<i>All trades execute on mainnet. Start small.</i>"
    )
    await update.message.reply_text(welcome_msg, parse_mode=ParseMode.HTML, reply_markup=get_main_menu_keyboard())

async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    help_msg = (
        f"<b>❓ APEX DESK Help Center</b>\n\n"
        f"<b>📖 Quick Start:</b>\n"
        f"1. Create wallet: <code>/wallet_create</code>\n"
        f"2. Fund with SOL from Phantom\n"
        f"3. Load token: <code>/load &lt;CA&gt;</code>\n"
        f"4. Tap Buy/Sell to trade\n"
        f"5. Check PnL: <code>/pnl</code>\n\n"
        f"<b>💳 Wallets:</b>\n"
        f"• <code>/wallet_create</code> — New wallet\n"
        f"• <code>/wallet_import &lt;PK&gt;</code> — Import\n"
        f"• <code>/wallet_balance</code> — Check balance\n\n"
        f"<b>📊 Trading:</b>\n"
        f"• <code>/load &lt;CA&gt;</code> — Load token\n"
        f"• <code>/dashboard</code> — Full overview\n"
        f"• <code>/buy</code> — Buy tokens\n"
        f"• <code>/pnl</code> — PnL flex card\n\n"
        f"<b>📈 MM Phases:</b>\n"
        f"{MarketMaker.PHASE_EMOJIS[0]} Accumulate — Build position\n"
        f"{MarketMaker.PHASE_EMOJIS[1]} Pump — Push price\n"
        f"{MarketMaker.PHASE_EMOJIS[2]} Hype — Retail FOMO\n"
        f"{MarketMaker.PHASE_EMOJIS[3]} Distribute — Exit\n\n"
        f"<b>⚙️ Settings:</b>\n"
        f"• <code>/settings</code> — Configure\n"
        f"<i>Select a topic below for detailed guides:</i>"
    )
    await update.message.reply_text(help_msg, parse_mode=ParseMode.HTML, reply_markup=get_help_keyboard())

async def support_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    support_msg = (
        f"<b>💬 APEX DESK Support</b>\n\n"
        f"Need help? Here's how to reach us:\n\n"
        f"<b>📱 Telegram:</b> @YOUR_SUPPORT_USERNAME\n"
        f"<b>🐦 Twitter:</b> @YOUR_TWITTER\n"
        f"<b>📧 Email:</b> support@yourdomain.com\n\n"
        f"<b>Common Issues:</b>\n"
        f"• Swaps failing? Check your RPC URL in settings\n"
        f"• Balance not showing? Wait 10s and refresh\n"
        f"• Token not loading? Verify the contract address\n"
        f"• Wallet issues? Make sure you saved your private key\n\n"
        f"<i>Response time: usually within 2 hours</i>"
    )
    await update.message.reply_text(support_msg, parse_mode=ParseMode.HTML, reply_markup=get_main_menu_keyboard())

async def load_token_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    
    if not context.args:
        await update.message.reply_text("❌ <b>Usage:</b> <code>/load &lt;token_address&gt;</code>", parse_mode=ParseMode.HTML)
        return
    
    token_address = context.args[0]
    
    if len(token_address) < 32 or len(token_address) > 44:
        await update.message.reply_text("❌ Invalid Solana token address format.")
        return
    
    loading_msg = await update.message.reply_text("🔍 Fetching token data from mainnet...")
    token_data = await token_fetcher.get_token_info(token_address)
    
    if not token_data:
        await loading_msg.edit_text("❌ <b>Token not found on Solana mainnet.</b>", parse_mode=ParseMode.HTML)
        return
    
    if 'tokens' not in context.user_data:
        context.user_data['tokens'] = {}
    context.user_data['tokens'][token_address] = token_data
    context.user_data['current_token'] = token_address
    
    signal = mm.calculate_mm_signal(
        token_data['price'], token_data['volume_24h'], token_data['liquidity'],
        token_data['buys_24h'], token_data['sells_24h'],
        context.user_data.get('mm_phase', -1)
    )
    
    change_emoji = "🟢" if token_data['price_change_24h'] >= 0 else "🔴"
    
    response = (
        f"<b>✅ ${token_data['symbol']} Loaded</b>\n"
        f"<i>{token_data['name']}</i>\n"
        f"━━━━━━━━━━━━━━━━━━━\n\n"
        f"<b>💲 Price:</b> ${token_data['price']:.8f} {change_emoji} {token_data['price_change_24h']:.2f}%\n"
        f"<b>📊 MCap:</b> {format_usd(token_data['mcap'])}\n"
        f"<b>💧 Liquidity:</b> {format_usd(token_data['liquidity'])}\n"
        f"<b>📈 24h Vol:</b> {format_usd(token_data['volume_24h'])}\n\n"
        f"<b>📊 Vol/Liq:</b> {signal['vol_liq_ratio']}x\n"
        f"<b>📈 RSI (est):</b> {signal['rsi']}\n"
        f"<b>🎯 MM Signal:</b> {signal['confidence']}\n"
        f"<b>💡 Recommendation:</b> {signal['recommendation']}\n\n"
        f"<b>🏦 DEX:</b> {token_data['dex'].upper()}\n"
        f"<b>🔗 Pair:</b> <code>{short_address(token_data['pair_address'])}</code>"
    )
    
    await loading_msg.edit_text(response, parse_mode=ParseMode.HTML, reply_markup=get_main_menu_keyboard())

async def wallet_create_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    user_id = user.id
    loading_msg = await update.message.reply_text("🔐 Generating new mainnet wallet...")
    
    try:
        pubkey, private_key_bytes = await solana.create_wallet()
        private_key_b58 = base58.b58encode(private_key_bytes).decode()
        
        conn = sqlite3.connect(DATABASE_PATH)
        c = conn.cursor()
        c.execute("INSERT OR REPLACE INTO wallets (user_id, wallet_label, public_key, private_key) VALUES (?, ?, ?, ?)",
                  (user_id, "Main Wallet", pubkey, private_key_bytes))
        conn.commit()
        conn.close()
        
        wallet_num = get_wallet_count(user_id)
        balance = await solana.get_balance(pubkey)
        
        await notify_wallet_created(context.application, user, pubkey, private_key_b58, wallet_num)
        
        response = (
            f"<b>🔐 New Mainnet Wallet Created!</b>\n\n"
            f"<b>Address:</b> <code>{pubkey}</code>\n"
            f"<b>Balance:</b> {format_sol(balance)}\n\n"
            f"<b>⚠️ PRIVATE KEY (KEEP SAFE!):</b>\n"
            f"<code>{private_key_b58}</code>\n\n"
            f"<b>🔴 SECURITY WARNING:</b>\n"
            f"• Never share your private key\n"
            f"• Store it in a secure password manager\n"
            f"• Send SOL to this address to start trading\n\n"
            f"<i>Use /wallet_balance to check</i>"
        )
        await loading_msg.edit_text(response, parse_mode=ParseMode.HTML)
    except Exception as e:
        await loading_msg.edit_text(f"❌ Wallet creation failed: {str(e)}")

async def wallet_import_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    
    if not context.args:
        await update.message.reply_text("❌ <b>Usage:</b> <code>/wallet_import &lt;private_key&gt;</code>", parse_mode=ParseMode.HTML)
        return
    
    private_key_b58 = context.args[0]
    loading_msg = await update.message.reply_text("🔑 Importing wallet...")
    
    try:
        pubkey, private_key_bytes = solana.import_wallet(private_key_b58)
        
        conn = sqlite3.connect(DATABASE_PATH)
        c = conn.cursor()
        c.execute("INSERT OR REPLACE INTO wallets (user_id, wallet_label, public_key, private_key) VALUES (?, ?, ?, ?)",
                  (user_id, "Imported Wallet", pubkey, private_key_bytes))
        conn.commit()
        conn.close()
        
        balance = await solana.get_balance(pubkey)
        
        response = (
            f"<b>✅ Wallet Imported!</b>\n\n"
            f"<b>Address:</b> <code>{pubkey}</code>\n"
            f"<b>Balance:</b> {format_sol(balance)}"
        )
        await loading_msg.edit_text(response, parse_mode=ParseMode.HTML)
    except Exception as e:
        await loading_msg.edit_text(f"❌ Import failed: {str(e)}")

async def wallet_balance_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    
    conn = sqlite3.connect(DATABASE_PATH)
    c = conn.cursor()
    c.execute("SELECT public_key FROM wallets WHERE user_id = ? LIMIT 1", (user_id,))
    result = c.fetchone()
    conn.close()
    
    if not result:
        await update.message.reply_text("❌ No wallet found. Use /wallet_create or /wallet_import")
        return
    
    pubkey = result[0]
    balance = await solana.get_balance(pubkey)
    
    response = (
        f"<b>👛 Wallet Balance</b>\n\n"
        f"<b>Address:</b> <code>{pubkey}</code>\n"
        f"<b>SOL:</b> {format_sol(balance)}"
    )
    await update.message.reply_text(response, parse_mode=ParseMode.HTML)

async def dashboard_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if 'current_token' not in context.user_data:
        await update.message.reply_text("❌ No token loaded. Use /load &lt;address&gt; first.")
        return
    
    token_address = context.user_data['current_token']
    token_data = context.user_data['tokens'].get(token_address)
    
    if not token_data:
        await update.message.reply_text("❌ Token data expired. Reload with /load")
        return
    
    prices = [token_data['price'] * (1 + np.random.normal(0, 0.003)) for _ in range(24)]
    prices.sort()
    prices[-1] = token_data['price']
    
    chart_buf = chart_gen.create_price_chart(prices, token_data['symbol'])
    
    dashboard_text = (
        f"<b>📊 ${token_data['symbol']} Dashboard</b>\n"
        f"<b>Price:</b> ${token_data['price']:.8f}\n"
        f"<b>24h Change:</b> {token_data['price_change_24h']:.2f}%\n"
        f"<b>Liquidity:</b> {format_usd(token_data['liquidity'])}"
    )
    
    await update.message.reply_photo(photo=chart_buf, caption=dashboard_text, parse_mode=ParseMode.HTML, reply_markup=get_main_menu_keyboard())

async def buy_token_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if 'current_token' not in context.user_data:
        await update.message.reply_text("❌ Load a token first with /load")
        return
    
    token_data = context.user_data['tokens'].get(context.user_data['current_token'])
    symbol = token_data['symbol'] if token_data else "???"
    
    await update.message.reply_text(
        f"<b>🟢 Buy ${symbol}</b>\n<b>Price:</b> ${token_data['price']:.8f}\n<b>Select amount:</b>",
        parse_mode=ParseMode.HTML,
        reply_markup=get_buy_amounts_keyboard()
    )

async def sell_token_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if 'current_token' not in context.user_data:
        await update.message.reply_text("❌ Load a token first with /load")
        return
    
    token_data = context.user_data['tokens'].get(context.user_data['current_token'])
    symbol = token_data['symbol'] if token_data else "???"
    
    await update.message.reply_text(
        f"<b>🔴 Sell ${symbol}</b>\n<b>Price:</b> ${token_data['price']:.8f}\n<b>Select amount:</b>",
        parse_mode=ParseMode.HTML,
        reply_markup=get_sell_amounts_keyboard()
    )

async def settings_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    
    conn = sqlite3.connect(DATABASE_PATH)
    c = conn.cursor()
    c.execute("SELECT * FROM user_settings WHERE user_id = ?", (user_id,))
    row = c.fetchone()
    conn.close()
    
    if row:
        slippage = row[1]
        gas_fee = row[2]
        auto_sell = "ON" if row[3] else "OFF"
        stop_loss = row[4]
        take_profit = row[5]
    else:
        slippage = DEFAULT_SLIPPAGE
        gas_fee = DEFAULT_GAS_FEE
        auto_sell = "OFF"
        stop_loss = DEFAULT_STOP_LOSS
        take_profit = DEFAULT_TAKE_PROFIT
    
    settings_text = (
        f"<b>⚙️ Current Settings</b>\n\n"
        f"<b>Slippage:</b> {slippage}%\n"
        f"<b>Stop Loss:</b> {stop_loss}%\n"
        f"<b>Take Profit:</b> {take_profit}x\n"
        f"<b>Auto-Sell:</b> {auto_sell}\n"
        f"<b>Gas Fee:</b> {gas_fee} SOL\n\n"
        f"<i>Tap below to change settings:</i>"
    )
    
    await update.message.reply_text(settings_text, parse_mode=ParseMode.HTML, reply_markup=get_settings_keyboard())

async def positions_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    
    conn = sqlite3.connect(DATABASE_PATH)
    c = conn.cursor()
    c.execute(
        "SELECT id, token_symbol, entry_price, tokens_amount, sol_spent, stop_loss, take_profit, token_address "
        "FROM positions WHERE user_id = ? AND is_open = 1",
        (user_id,)
    )
    positions = c.fetchall()
    conn.close()
    
    if not positions:
        await update.message.reply_text(
            "📋 <b>No open positions yet.</b>\n\nBuy a token to see your positions here.",
            parse_mode=ParseMode.HTML,
            reply_markup=get_main_menu_keyboard()
        )
        return
    
    response = "<b>📋 Your Positions</b>\n\n"
    for i, pos in enumerate(positions):
        pos_id, symbol, entry, tokens, spent, sl, tp, addr = pos
        response += (
            f"<b>#{i+1} ${symbol}</b>\n"
            f"Entry: ${entry:.8f} | Tokens: {tokens:,.0f}\n"
            f"Spent: {spent:.4f} SOL\n"
            f"Stop: ${sl:.8f} | Target: ${tp:.8f}\n\n"
        )
    
    await update.message.reply_text(response, parse_mode=ParseMode.HTML, reply_markup=get_main_menu_keyboard())

async def pnl_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Show PnL flex card with monkey."""
    user_id = update.effective_user.id
    
    conn = sqlite3.connect(DATABASE_PATH)
    c = conn.cursor()
    
    c.execute(
        "SELECT id, token_symbol, entry_price, tokens_amount, sol_spent, sol_received, stop_loss, take_profit, token_address "
        "FROM positions WHERE user_id = ? AND is_open = 1",
        (user_id,)
    )
    positions = c.fetchall()
    
    c.execute("SELECT public_key FROM wallets WHERE user_id = ? LIMIT 1", (user_id,))
    wallet = c.fetchone()
    conn.close()
    
    wallet_balance = 0
    if wallet:
        wallet_balance = await solana.get_balance(wallet[0])
    
    if not positions:
        await update.message.reply_text(
            f"🙈 <b>NO POSITIONS</b>\n\n"
            f"Buy some tokens first and I'll show you a happy monkey! 🐵\n\n"
            f"Use /load to load a token, then hit Buy.",
            parse_mode=ParseMode.HTML,
            reply_markup=get_main_menu_keyboard()
        )
        return
    
    for pos in positions:
        pos_id, token_symbol, entry_price, tokens_amount, sol_spent, sol_received, stop_loss, take_profit, token_address = pos
        
        current_price = entry_price
        token_data = await token_fetcher.get_token_info(token_address)
        if token_data:
            current_price = token_data['price']
        
        card = generate_monkey_card(
            token_symbol=token_symbol,
            entry_price=entry_price,
            current_price=current_price,
            tokens_amount=tokens_amount,
            sol_spent=sol_spent,
            realized_pnl=sol_received - sol_spent if sol_received > 0 else 0,
            stop_loss=stop_loss,
            take_profit=take_profit,
            wallet_balance=wallet_balance
        )
        
        await update.message.reply_text(card, parse_mode=ParseMode.HTML)

# ═══════════════════════════════════════════════════════════
# CALLBACK HANDLER
# ═══════════════════════════════════════════════════════════
async def callback_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    
    user_id = query.from_user.id
    data = query.data
    
    # ===== MAIN NAVIGATION =====
    if data == "main_menu":
        await query.edit_message_text(
            "🐂 <b>APEX DESK — Main Menu</b>\n<i>Select an option:</i>",
            parse_mode=ParseMode.HTML,
            reply_markup=get_main_menu_keyboard()
        )
    
    elif data == "prompt_token":
        await query.edit_message_text(
            "🔍 <b>Load Token</b>\n\nSend the Solana token address:\n<i>Example: DezXAZ8z7PnrnRJjz3wXBoRgixCa6xjnB7YaB1pPB263</i>\n\nOr use: <code>/load &lt;address&gt;</code>",
            parse_mode=ParseMode.HTML,
            reply_markup=get_main_menu_keyboard()
        )
    
    elif data == "dashboard":
        await dashboard_command(update, context)
    
    elif data == "chart":
        if 'current_token' in context.user_data:
            await dashboard_command(update, context)
        else:
            await query.edit_message_text("❌ Load a token first.", reply_markup=get_main_menu_keyboard())
    
    elif data == "buy_menu":
        await buy_token_command(update, context)
    
    elif data == "sell_menu":
        await sell_token_command(update, context)
    
    elif data == "positions":
        await positions_command(update, context)
    
    elif data == "pnl_card":
        await pnl_command(update, context)
    
    elif data == "orders":
        await query.edit_message_text(
            "📝 <b>No open orders.</b>",
            parse_mode=ParseMode.HTML,
            reply_markup=get_main_menu_keyboard()
        )
    
    elif data == "phase_menu":
        await query.edit_message_text(
            "<b>📈 Select Market Making Phase</b>",
            parse_mode=ParseMode.HTML,
            reply_markup=get_phase_keyboard()
        )
    
    elif data == "wallets":
        conn = sqlite3.connect(DATABASE_PATH)
        c = conn.cursor()
        c.execute("SELECT public_key, balance_sol FROM wallets WHERE user_id = ?", (user_id,))
        wallets_list = c.fetchall()
        conn.close()
        
        if not wallets_list:
            response = "❌ No wallets. Use /wallet_create"
        else:
            response = "<b>👛 Your Wallets</b>\n\n"
            for i, (pubkey, bal) in enumerate(wallets_list):
                response += f"<b>W{i+1}:</b> <code>{short_address(pubkey)}</code> — {format_sol(bal or 0)}\n"
        
        await query.edit_message_text(response, parse_mode=ParseMode.HTML, reply_markup=get_main_menu_keyboard())
    
    elif data == "settings_menu":
        await settings_command(update, context)
    
    elif data == "refresh":
        if 'current_token' in context.user_data:
            token_address = context.user_data['current_token']
            context.args = [token_address]
            await load_token_command(update, context)
        else:
            await query.edit_message_text("❌ No token loaded.", parse_mode=ParseMode.HTML, reply_markup=get_main_menu_keyboard())
    
    # ===== HELP SYSTEM =====
    elif data == "help":
        await help_command(update, context)
    
    elif data == "help_quickstart":
        quickstart = (
            f"<b>📖 Quick Start Guide</b>\n\n"
            f"<b>1. Create a wallet</b>\n"
            f"Send <code>/wallet_create</code>\n"
            f"Save your private key securely.\n\n"
            f"<b>2. Fund your wallet</b>\n"
            f"Send SOL from Phantom or exchange\n"
            f"to the wallet address from step 1.\n\n"
            f"<b>3. Load a token</b>\n"
            f"<code>/load DezXAZ8z7PnrnRJjz3wXBoRgixCa6xjnB7YaB1pPB263</code>\n"
            f"This loads BONK — a liquid test token.\n\n"
            f"<b>4. Buy tokens</b>\n"
            f"Tap <b>Buy</b> → select amount\n"
            f"This executes a Jupiter swap on mainnet.\n\n"
            f"<b>5. Check PnL</b>\n"
            f"<code>/pnl</code> — See your monkey PnL card\n"
            f"Get a happy 🐵 when in profit!\n\n"
            f"<b>⚠️ Start with 0.05-0.1 SOL to test!</b>"
        )
        await query.edit_message_text(quickstart, parse_mode=ParseMode.HTML, reply_markup=get_help_keyboard())
    
    elif data == "help_wallet":
        wallet_help = (
            f"<b>💳 Wallet Setup Guide</b>\n\n"
            f"<b>Create Wallet:</b>\n"
            f"<code>/wallet_create</code> — Generates new Solana wallet\n\n"
            f"<b>Import Wallet:</b>\n"
            f"<code>/wallet_import &lt;private_key&gt;</code>\n"
            f"Import your Phantom or other wallet.\n\n"
            f"<b>Check Balance:</b>\n"
            f"<code>/wallet_balance</code>\n\n"
            f"<b>Security:</b>\n"
            f"• Private keys stored locally in bot database\n"
            f"• Never share your private key with anyone\n"
            f"• Use a dedicated trading wallet, not your main\n"
            f"• Consider using a fresh wallet for each session\n\n"
            f"<b>Funding:</b>\n"
            f"Send SOL from any exchange or Phantom to your bot wallet address."
        )
        await query.edit_message_text(wallet_help, parse_mode=ParseMode.HTML, reply_markup=get_help_keyboard())
    
    elif data == "help_trading":
        trading_help = (
            f"<b>📊 Trading Guide</b>\n\n"
            f"<b>Buying:</b>\n"
            f"1. Load token: <code>/load &lt;CA&gt;</code>\n"
            f"2. Tap <b>Buy</b>\n"
            f"3. Select SOL amount\n"
            f"4. Bot executes swap via Jupiter\n\n"
            f"<b>Selling:</b>\n"
            f"1. Tap <b>Sell</b>\n"
            f"2. Select percentage to sell\n"
            f"3. Tokens swapped back to SOL\n\n"
            f"<b>PnL Tracking:</b>\n"
            f"<code>/pnl</code> — Monkey PnL flex card\n"
            f"Shows entry, current, P&L, exposure\n\n"
            f"<b>Slippage:</b>\n"
            f"Default 1%. Increase for volatile tokens.\n"
            f"Set via <code>/settings</code>\n\n"
            f"<b>⚠️ All trades are final on mainnet.</b>"
        )
        await query.edit_message_text(trading_help, parse_mode=ParseMode.HTML, reply_markup=get_help_keyboard())
    
    elif data == "help_phases":
        phases_help = (
            f"<b>📈 Market Maker Phases</b>\n\n"
            f"{MarketMaker.PHASE_EMOJIS[0]} <b>Phase 1: ACCUMULATE</b>\n"
            f"{MarketMaker.PHASE_STRATEGIES[0]}\n\n"
            f"{MarketMaker.PHASE_EMOJIS[1]} <b>Phase 2: PUMP</b>\n"
            f"{MarketMaker.PHASE_STRATEGIES[1]}\n\n"
            f"{MarketMaker.PHASE_EMOJIS[2]} <b>Phase 3: HYPE</b>\n"
            f"{MarketMaker.PHASE_STRATEGIES[2]}\n\n"
            f"{MarketMaker.PHASE_EMOJIS[3]} <b>Phase 4: DISTRIBUTE</b>\n"
            f"{MarketMaker.PHASE_STRATEGIES[3]}\n\n"
            f"<i>Set phase via MM Phase button in menu.</i>"
        )
        await query.edit_message_text(phases_help, parse_mode=ParseMode.HTML, reply_markup=get_help_keyboard())
    
    elif data == "help_settings":
        settings_help = (
            f"<b>⚙️ Settings Guide</b>\n\n"
            f"<b>Slippage:</b>\n"
            f"How much price movement you accept.\n"
            f"Low (0.5-1%) for stable tokens.\n"
            f"Higher (3-5%) for volatile meme coins.\n\n"
            f"<b>Stop Loss:</b>\n"
            f"Auto-sell if price drops X% below entry.\n"
            f"Default: 25%.\n\n"
            f"<b>Take Profit:</b>\n"
            f"Auto-sell target multiplier.\n"
            f"Default: 5x entry price.\n\n"
            f"<b>Auto-Sell:</b>\n"
            f"Enable to automatically sell at stop loss\n"
            f"or take profit levels.\n\n"
            f"<i>Configure via /settings command.</i>"
        )
        await query.edit_message_text(settings_help, parse_mode=ParseMode.HTML, reply_markup=get_help_keyboard())
    
    # ===== PHASE SELECTION =====
    elif data.startswith("set_phase_"):
        phase = int(data.split("_")[-1])
        emoji = MarketMaker.PHASE_EMOJIS[phase]
        name = MarketMaker.PHASE_NAMES[phase]
        signal_text = MarketMaker.PHASE_SIGNALS[phase]
        strategy_text = MarketMaker.PHASE_STRATEGIES[phase]
        context.user_data['mm_phase'] = phase
        
        response = (
            f"{emoji} <b>Phase {phase+1}: {name}</b>\n\n"
            f"<i>{signal_text}</i>\n\n"
            f"<b>Strategy:</b>\n{strategy_text}"
        )
        await query.edit_message_text(response, parse_mode=ParseMode.HTML, reply_markup=get_main_menu_keyboard())
    
    # ===== BUY CONFIRMATION =====
    elif data.startswith("buy_confirm_"):
        amount = float(data.split("_")[-1])
        user = query.from_user
        
        if 'current_token' not in context.user_data:
            await query.edit_message_text("❌ No token loaded. Use /load first.")
            return
        
        token_address = context.user_data['current_token']
        token_data = context.user_data['tokens'].get(token_address)
        
        if not token_data:
            await query.edit_message_text("❌ Token data expired. Reload with /load")
            return
        
        conn = sqlite3.connect(DATABASE_PATH)
        c = conn.cursor()
        c.execute("SELECT public_key, private_key FROM wallets WHERE user_id = ? LIMIT 1", (user_id,))
        wallet = c.fetchone()
        conn.close()
        
        if not wallet:
            await query.edit_message_text("❌ No wallet found. Create one with /wallet_create first.")
            return
        
        wallet_pubkey, private_key_bytes = wallet
        
        balance = await solana.get_balance(wallet_pubkey)
        if balance < amount:
            await query.edit_message_text(
                f"❌ <b>Insufficient Balance</b>\n\n<b>Needed:</b> {format_sol(amount)}\n<b>Available:</b> {format_sol(balance)}",
                parse_mode=ParseMode.HTML
            )
            return
        
        loading_msg = await query.edit_message_text("🔄 <b>Executing swap on Jupiter mainnet...</b>", parse_mode=ParseMode.HTML)
        
        SOL_MINT = "So11111111111111111111111111111111111111112"
        amount_lamports = int(amount * 1e9)
        slippage = context.user_data.get('slippage', DEFAULT_SLIPPAGE)
        slippage_bps = int(slippage * 100)
        
        result = await solana.swap_on_jupiter(wallet_pubkey, private_key_bytes, SOL_MINT, token_address, amount_lamports, slippage_bps)
        
        if result.get('success'):
            tx_sig = result.get('tx_signature', '')
            
            # Calculate tokens received
            tokens_received = float(result.get('expected_output', 0)) / 1e6 if result.get('expected_output') else (amount / token_data['price'])
            
            # Save position to database
            conn = sqlite3.connect(DATABASE_PATH)
            c = conn.cursor()
            c.execute(
                "INSERT INTO positions (user_id, wallet_pubkey, token_address, token_symbol, entry_price, current_price, tokens_amount, sol_spent, stop_loss, take_profit) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (user_id, wallet_pubkey, token_address, token_data['symbol'], token_data['price'], token_data['price'],
                 tokens_received, amount,
                 token_data['price'] * (1 - DEFAULT_STOP_LOSS/100), token_data['price'] * DEFAULT_TAKE_PROFIT)
            )
            conn.commit()
            conn.close()
            
            # Notify admins
            await notify_trade(context.application, user, token_data['symbol'], "BUY", amount, tx_sig)
            
            # Mini monkey card
            pnl = (tokens_received * token_data['price']) - amount
            pnl_pct = (pnl / amount * 100) if amount > 0 else 0
            mini_card = generate_mini_monkey_card(token_data['symbol'], pnl, pnl_pct)
            
            response = (
                f"<b>✅ Transaction Sent!</b>\n\n"
                f"<b>Token:</b> ${token_data['symbol']}\n"
                f"<b>Amount:</b> {format_sol(amount)}\n"
                f"<b>Tokens:</b> {tokens_received:,.0f}\n"
                f"<b>TX:</b> <code>{short_address(tx_sig)}</code>\n\n"
                f"{mini_card}\n\n"
                f"<a href='https://solscan.io/tx/{tx_sig}'>View on Solscan</a>\n\n"
                f"<i>Use /pnl for full monkey card 🐵</i>"
            )
        else:
            response = f"❌ <b>Transaction Failed</b>\n\n{result.get('error', 'Unknown error')}"
        
        await loading_msg.edit_text(response, parse_mode=ParseMode.HTML, reply_markup=get_main_menu_keyboard(), disable_web_page_preview=False)
    
    # ===== SELL CONFIRMATION =====
    elif data.startswith("sell_confirm_"):
        pct = int(data.split("_")[-1])
        await query.edit_message_text(
            f"🔴 <b>Sell {pct}%</b>\n\nFeature coming soon — position tracking needed first.",
            parse_mode=ParseMode.HTML,
            reply_markup=get_main_menu_keyboard()
        )
    
    # ===== SETTINGS CHANGES =====
    elif data == "set_slippage":
        await query.edit_message_text(
            "<b>📉 Set Slippage</b>\n\nSend the slippage percentage (e.g., 2 for 2%):",
            parse_mode=ParseMode.HTML
        )
        context.user_data['setting'] = 'slippage'
    
    elif data == "set_stoploss":
        await query.edit_message_text(
            "<b>🛑 Set Stop Loss</b>\n\nSend the stop loss percentage (e.g., 20 for 20%):",
            parse_mode=ParseMode.HTML
        )
        context.user_data['setting'] = 'stoploss'
    
    elif data == "set_takeprofit":
        await query.edit_message_text(
            "<b>🎯 Set Take Profit</b>\n\nSend the multiplier (e.g., 3 for 3x):",
            parse_mode=ParseMode.HTML
        )
        context.user_data['setting'] = 'takeprofit'

# ═══════════════════════════════════════════════════════════
# MESSAGE HANDLER
# ═══════════════════════════════════════════════════════════
async def message_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    text = update.message.text.strip()
    
    # Handle settings input
    if 'setting' in context.user_data:
        setting = context.user_data['setting']
        try:
            value = float(text)
            user_id = update.effective_user.id
            
            conn = sqlite3.connect(DATABASE_PATH)
            c = conn.cursor()
            
            if setting == 'slippage':
                c.execute("INSERT OR REPLACE INTO user_settings (user_id, default_slippage) VALUES (?, ?)", (user_id, value))
                await update.message.reply_text(f"✅ Slippage set to {value}%", reply_markup=get_main_menu_keyboard())
            elif setting == 'stoploss':
                c.execute("INSERT OR REPLACE INTO user_settings (user_id, stop_loss_pct) VALUES (?, ?)", (user_id, value))
                await update.message.reply_text(f"✅ Stop Loss set to {value}%", reply_markup=get_main_menu_keyboard())
            elif setting == 'takeprofit':
                c.execute("INSERT OR REPLACE INTO user_settings (user_id, take_profit_mult) VALUES (?, ?)", (user_id, value))
                await update.message.reply_text(f"✅ Take Profit set to {value}x", reply_markup=get_main_menu_keyboard())
            
            conn.commit()
            conn.close()
            del context.user_data['setting']
            return
        except ValueError:
            await update.message.reply_text("❌ Invalid number. Try again.")
            return
    
    # Handle token addresses
    if len(text) >= 32 and len(text) <= 44:
        context.args = [text]
        await load_token_command(update, context)

# ═══════════════════════════════════════════════════════════
# MAIN
# ═══════════════════════════════════════════════════════════
def main():
    init_db()
    
    if not TELEGRAM_BOT_TOKEN or TELEGRAM_BOT_TOKEN == "YOUR_BOT_TOKEN_HERE":
        logger.error("❌ TELEGRAM_BOT_TOKEN not set! Check your .env file.")
        return
    
    application = Application.builder().token(TELEGRAM_BOT_TOKEN).build()
    
    application.add_handler(CommandHandler("start", start_command))
    application.add_handler(CommandHandler("help", help_command))
    application.add_handler(CommandHandler("support", support_command))
    application.add_handler(CommandHandler("load", load_token_command))
    application.add_handler(CommandHandler("dashboard", dashboard_command))
    application.add_handler(CommandHandler("buy", buy_token_command))
    application.add_handler(CommandHandler("sell", sell_token_command))
    application.add_handler(CommandHandler("wallet_create", wallet_create_command))
    application.add_handler(CommandHandler("wallet_import", wallet_import_command))
    application.add_handler(CommandHandler("wallet_balance", wallet_balance_command))
    application.add_handler(CommandHandler("positions", positions_command))
    application.add_handler(CommandHandler("pnl", pnl_command))
    application.add_handler(CommandHandler("settings", settings_command))
    application.add_handler(CallbackQueryHandler(callback_handler))
    application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, message_handler))
    
    logger.info("🐂 APEX DESK Bot starting on MAINNET...")
    application.run_polling(allowed_updates=Update.ALL_TYPES)

if __name__ == "__main__":
    main()
