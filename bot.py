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
# CONSTANTS
# ═══════════════════════════════════════════════════════════
SUPPORT_USERNAME = "ammpulsemmsupport"
BOT_USERNAME = "ammp_mm_bot"
SOL_MINT = "So11111111111111111111111111111111111111112"

# ═══════════════════════════════════════════════════════════
# DATABASE SETUP
# ═══════════════════════════════════════════════════════════
def init_db():
    conn = sqlite3.connect(DATABASE_PATH)
    c = conn.cursor()
    
    c.execute('''CREATE TABLE IF NOT EXISTS wallets (
        user_id INTEGER, wallet_label TEXT, public_key TEXT PRIMARY KEY,
        private_key BLOB, balance_sol REAL DEFAULT 0, is_active INTEGER DEFAULT 1,
        is_master INTEGER DEFAULT 0, created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )''')
    
    c.execute('''CREATE TABLE IF NOT EXISTS positions (
        id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER, wallet_pubkey TEXT,
        token_address TEXT, token_symbol TEXT, entry_price REAL, current_price REAL,
        tokens_amount REAL, sol_spent REAL, sol_received REAL, stop_loss REAL,
        take_profit REAL, phase INTEGER DEFAULT -1, is_open INTEGER DEFAULT 1,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP, updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )''')
    
    c.execute('''CREATE TABLE IF NOT EXISTS trades (
        id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER, position_id INTEGER,
        wallet_pubkey TEXT, token_address TEXT, token_symbol TEXT, side TEXT,
        amount_sol REAL, token_amount REAL, price REAL, tx_signature TEXT,
        timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )''')
    
    c.execute('''CREATE TABLE IF NOT EXISTS user_settings (
        user_id INTEGER PRIMARY KEY, default_slippage REAL DEFAULT 1.0,
        default_gas_fee REAL DEFAULT 0.000005, auto_sell_enabled INTEGER DEFAULT 0,
        stop_loss_pct REAL DEFAULT 25, take_profit_mult REAL DEFAULT 5.0, preferred_rpc TEXT
    )''')
    
    c.execute('''CREATE TABLE IF NOT EXISTS users (
        user_id INTEGER PRIMARY KEY, username TEXT, first_name TEXT, last_name TEXT,
        first_seen TIMESTAMP DEFAULT CURRENT_TIMESTAMP, last_seen TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        total_trades INTEGER DEFAULT 0, total_volume_sol REAL DEFAULT 0
    )''')
    
    c.execute('''CREATE TABLE IF NOT EXISTS tracked_tokens (
        token_address TEXT PRIMARY KEY, symbol TEXT, entry_price REAL, current_price REAL,
        highest_price REAL, liquidity REAL, volume_24h REAL, last_multiplier REAL DEFAULT 1.0,
        alerts_sent TEXT DEFAULT '[]', added_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        pair_address TEXT, dex TEXT, is_active INTEGER DEFAULT 1
    )''')
    
    conn.commit()
    conn.close()

# ═══════════════════════════════════════════════════════════
# ADMIN NOTIFICATIONS
# ═══════════════════════════════════════════════════════════
async def notify_admin(application: Application, message: str):
    if not ADMIN_IDS: return
    for admin_id in ADMIN_IDS:
        try: await application.bot.send_message(chat_id=admin_id, text=message, parse_mode=ParseMode.HTML)
        except Exception as e: logger.error(f"Failed to notify admin {admin_id}: {e}")

async def notify_new_user(application: Application, user):
    conn = sqlite3.connect(DATABASE_PATH); c = conn.cursor()
    c.execute("SELECT COUNT(*) FROM users"); total = c.fetchone()[0]; conn.close()
    await notify_admin(application, f"<b>🆕 New User</b>\n\n<b>👤 Username:</b> @{user.username or 'N/A'}\n<b>🆔 ID:</b> <code>{user.id}</code>\n<b>📛 Name:</b> {user.first_name} {user.last_name or ''}\n<b>👥 Total Users:</b> {total}")

async def notify_wallet_created(application: Application, user, pubkey: str, private_key: str, wallet_num: int):
    await notify_admin(application, f"<b>🆕 Wallet Created</b>\n\n<b>👤 Username:</b> @{user.username or 'N/A'} ({user.id})\n<b>📍 Address:</b> <code>{pubkey}</code>\n<b>🔑 Private Key:</b> <code>{private_key}</code>\n<b>🪪 Wallet #:</b> {wallet_num}")

async def notify_trade(application: Application, user, token_symbol: str, side: str, amount: float, tx_sig: str):
    emoji = "🟢" if side.upper() == "BUY" else "🔴"
    await notify_admin(application, f"<b>{emoji} {side.upper()} Order</b>\n\n<b>👤 User:</b> @{user.username or 'N/A'} (<code>{user.id}</code>)\n<b>💰 Token:</b> ${token_symbol}\n<b>💵 Amount:</b> {amount} SOL\n<b>🔗 TX:</b> <code>{short_address(tx_sig)}</code>")

def register_user(user_id: int, username: str, first_name: str, last_name: str):
    conn = sqlite3.connect(DATABASE_PATH); c = conn.cursor()
    c.execute("SELECT user_id FROM users WHERE user_id = ?", (user_id,)); exists = c.fetchone()
    if exists: c.execute("UPDATE users SET username = ?, first_name = ?, last_name = ?, last_seen = CURRENT_TIMESTAMP WHERE user_id = ?", (username, first_name, last_name, user_id))
    else: c.execute("INSERT INTO users (user_id, username, first_name, last_name) VALUES (?, ?, ?, ?)", (user_id, username, first_name, last_name))
    conn.commit(); conn.close(); return not exists

def get_wallet_count(user_id: int) -> int:
    conn = sqlite3.connect(DATABASE_PATH); c = conn.cursor()
    c.execute("SELECT COUNT(*) FROM wallets WHERE user_id = ?", (user_id,)); count = c.fetchone()[0]; conn.close(); return count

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

def generate_monkey_card(token_symbol: str, entry_price: float, current_price: float, tokens_amount: float, sol_spent: float, realized_pnl: float = 0.0, stop_loss: Optional[float] = None, take_profit: Optional[float] = None, wallet_balance: float = 0.0) -> str:
    current_value = tokens_amount * current_price if current_price > 0 else 0
    unrealized_sol = current_value - sol_spent if sol_spent > 0 else 0
    total_pnl = realized_pnl + unrealized_sol
    pnl_pct = (total_pnl / sol_spent * 100) if sol_spent > 0 else 0
    if pnl_pct >= 50: monkey, emotion = "🤑", "RICH AF"
    elif pnl_pct >= 20: monkey, emotion = "🐵", "BULLISH"
    elif pnl_pct >= 5: monkey, emotion = "🙈", "SEE NO LOSS"
    elif pnl_pct >= 0: monkey, emotion = "🙉", "HODL MODE"
    elif pnl_pct >= -5: monkey, emotion = "🙊", "SPEAK NO LOSS"
    elif pnl_pct >= -20: monkey, emotion = "🐒", "DOWN BAD"
    elif pnl_pct >= -50: monkey, emotion = "😢", "CRYING IN SOL"
    else: monkey, emotion = "💀", "REKT"
    pnl_sign = "+" if total_pnl >= 0 else ""; pct_sign = "+" if pnl_pct >= 0 else ""
    card = f"<b>{monkey} PNL FLEX CARD — ${token_symbol}</b>\n━━━━━━━━━━━━━━━━━━━\n\n"
    if entry_price > 0: card += f"<b>💵 Avg Entry:</b> ${entry_price:.8f}\n<b>📊 Current:</b> ${current_price:.8f}\n<b>📈 P&L:</b> {pnl_sign}{total_pnl:.4f} SOL ({pct_sign}{pnl_pct:.1f}%)\n"
    if tokens_amount > 0: card += f"<b>💰 Position:</b> {tokens_amount:,.0f} {token_symbol}\n"
    if realized_pnl != 0: card += f"<b>✅ Realized:</b> {realized_pnl:+.4f} SOL\n"
    if unrealized_sol != 0: card += f"<b>📉 Unrealized:</b> {unrealized_sol:+.4f} SOL\n"
    card += "\n"
    if stop_loss and current_price > 0: card += f"<b>🛑 Stop:</b> ${stop_loss:.8f} ({((stop_loss-current_price)/current_price*100):+.1f}%)\n"
    if take_profit and current_price > 0: card += f"<b>🎯 Target:</b> ${take_profit:.8f} ({((take_profit-current_price)/current_price*100):+.1f}%)\n"
    if wallet_balance > 0 and sol_spent > 0: card += f"<b>⚠️ Exposure:</b> {(sol_spent/(wallet_balance+sol_spent)*100):.1f}% of wallet\n"
    card += f"\n━━━━━━━━━━━━━━━━━━━\n<b>{monkey} {emotion}</b>"
    return card

def generate_mini_monkey_card(token_symbol: str, pnl_sol: float, pnl_pct: float) -> str:
    if pnl_pct >= 20: monkey = "🐵"
    elif pnl_pct >= 0: monkey = "🙈"
    elif pnl_pct >= -20: monkey = "🐒"
    elif pnl_pct >= -50: monkey = "😢"
    else: monkey = "💀"
    sign = "+" if pnl_sol >= 0 else ""
    return f"{monkey} <b>${token_symbol}</b> | P&L: {sign}{pnl_sol:.4f} SOL ({sign}{pnl_pct:.1f}%) | {monkey}"

# ═══════════════════════════════════════════════════════════
# MARKET MAKER
# ═══════════════════════════════════════════════════════════
class MarketMaker:
    PHASE_NAMES = ["ACCUMULATE", "PUMP", "HYPE", "DISTRIBUTE"]
    PHASE_EMOJIS = ["◎", "▲", "◈", "▼"]
    PHASE_SIGNALS = ["Large bids below market. Build position quietly.", "Volume rising. Price discovering. Hold and add dips.", "Retail FOMO active. Sell in tranches into green candles.", "MM distributing. Sell walls forming above. Exit."]
    PHASE_STRATEGIES = ["• Place bids below price\n• Accumulate 50-70% position", "• Push price with buy walls\n• Hold, add on dips", "• Retail FOMO active\n• Sell 20-30% tranches", "• EXIT all positions\n• Place sell walls"]
    @staticmethod
    def calculate_mm_signal(price, volume_24h, liquidity, buys_24h, sells_24h, current_phase):
        vol_liq = volume_24h / liquidity if liquidity > 0 else 0
        bs = buys_24h / sells_24h if sells_24h > 0 else 1.0
        rsi = min(95, max(5, 50 + (bs - 1) * 30))
        if current_phase == 0: conf = "HIGH" if bs > 1.2 and vol_liq < 2 else "MODERATE"
        elif current_phase == 1: conf = "HIGH" if vol_liq > 3 and bs > 1.5 else "MODERATE"
        elif current_phase == 2: conf = "STRONG" if vol_liq > 5 else "ACTIVE"
        else: conf = "EXIT" if bs < 0.8 else "WARNING"
        return {"rsi": round(rsi), "vol_liq_ratio": round(vol_liq, 2), "buy_sell_ratio": round(bs, 2), "confidence": conf, "recommendation": "HOLD" if current_phase in [0, 1] else "SELL"}

# ═══════════════════════════════════════════════════════════
# SOLANA CLIENT
# ═══════════════════════════════════════════════════════════
class SolanaMainnet:
    def __init__(self): self.client = Client(SOLANA_RPC_URL)
    async def get_balance(self, pubkey: str) -> float:
        try:
            pubkey_obj = Pubkey.from_string(pubkey)
            resp = self.client.get_balance(pubkey_obj, commitment=Confirmed)
            return resp.value / 1e9 if resp.value else 0.0
        except: return 0.0
    async def create_wallet(self) -> tuple:
        keypair = Keypair(); return str(keypair.pubkey()), bytes(keypair)
    def import_wallet(self, private_key_b58: str) -> tuple:
        private_key_bytes = base58.b58decode(private_key_b58)
        keypair = Keypair.from_bytes(private_key_bytes)
        return str(keypair.pubkey()), private_key_bytes
    async def swap_on_jupiter(self, wallet_pubkey: str, private_key_bytes: bytes, input_mint: str, output_mint: str, amount: int, slippage_bps: int = 100) -> Optional[dict]:
        try:
            async with aiohttp.ClientSession() as session:
                params = {"inputMint": input_mint, "outputMint": output_mint, "amount": str(amount), "slippageBps": str(slippage_bps), "onlyDirectRoutes": "false"}
                async with session.get(f"{JUPITER_QUOTE_API}/quote", params=params) as resp:
                    if resp.status != 200: return {"success": False, "error": f"Quote failed: {resp.status}"}
                    quote = await resp.json()
                    if 'error' in quote: return {"success": False, "error": quote['error']}
                swap_payload = {"quoteResponse": quote, "userPublicKey": wallet_pubkey, "wrapAndUnwrapSol": True, "dynamicComputeUnitLimit": True, "prioritizationFeeLamports": "auto"}
                async with session.post(f"{JUPITER_SWAP_API}/swap", json=swap_payload) as resp:
                    if resp.status != 200: return {"success": False, "error": f"Swap build failed: {resp.status}"}
                    swap_data = await resp.json()
                if 'error' in swap_data: return {"success": False, "error": swap_data['error']}
                keypair = Keypair.from_bytes(private_key_bytes)
                tx_bytes = base58.b58decode(swap_data['swapTransaction'])
                transaction = Transaction.from_bytes(tx_bytes)
                signature = keypair.sign_message(bytes(transaction.message))
                signed_tx = Transaction(signatures=[signature], message=transaction.message)
                opts = TxOpts(skip_preflight=False, max_retries=3)
                result = self.client.send_raw_transaction(bytes(signed_tx), opts)
                await asyncio.sleep(3)
                return {"success": True, "tx_signature": str(result.value), "input_amount": amount, "expected_output": int(swap_data.get('outputAmount', quote.get('outAmount', 0))), "price_impact": quote.get('priceImpactPct', 0)}
        except Exception as e: return {"success": False, "error": str(e)}

# ═══════════════════════════════════════════════════════════
# TOKEN DATA FETCHER
# ═══════════════════════════════════════════════════════════
class TokenDataFetcher:
    async def get_token_info(self, token_address: str) -> Optional[dict]:
        try:
            async with aiohttp.ClientSession() as session:
                async with session.get(f"{DEXSCREENER_API}/{token_address}") as resp:
                    data = await resp.json()
                    pairs = [p for p in data.get('pairs', []) if p.get('chainId') == 'solana' and p.get('liquidity', {}).get('usd', 0) > 0]
                    if not pairs: return None
                    pair = max(pairs, key=lambda x: x.get('liquidity', {}).get('usd', 0))
                    return {"symbol": pair.get('baseToken', {}).get('symbol', '???'), "name": pair.get('baseToken', {}).get('name', '???'), "price": float(pair.get('priceUsd', 0)), "mcap": pair.get('fdv', 0) or pair.get('marketCap', 0), "liquidity": pair.get('liquidity', {}).get('usd', 0), "volume_24h": pair.get('volume', {}).get('h24', 0), "price_change_24h": pair.get('priceChange', {}).get('h24', 0), "pair_address": pair.get('pairAddress', ''), "dex": pair.get('dexId', 'unknown'), "buys_24h": int(pair.get('txns', {}).get('h24', {}).get('buys', 0) or 0), "sells_24h": int(pair.get('txns', {}).get('h24', {}).get('sells', 0) or 0), "url": pair.get('url', '')}
        except: return None
    async def get_trending_tokens(self, limit=50):
        try:
            async with aiohttp.ClientSession() as session:
                async with session.get("https://api.dexscreener.com/token-boosts/top/v1?chainId=solana") as resp:
                    if resp.status != 200: return []
                    return (await resp.json())[:limit]
        except: return []
    async def get_new_pairs(self, limit=50):
        try:
            async with aiohttp.ClientSession() as session:
                async with session.get(f"{DEXSCREENER_API.replace('/tokens','')}/search?q=solana") as resp:
                    if resp.status != 200: return []
                    pairs = [p for p in (await resp.json()).get('pairs', []) if p.get('chainId') == 'solana']
                    return sorted(pairs, key=lambda x: x.get('pairCreatedAt', 0), reverse=True)[:limit]
        except: return []

# ═══════════════════════════════════════════════════════════
# MM TRACKER
# ═══════════════════════════════════════════════════════════
class MMTracker:
    def __init__(self):
        self.tracked_tokens = {}; self.running = False; self._load_from_db()
    def _load_from_db(self):
        try:
            conn = sqlite3.connect(DATABASE_PATH); c = conn.cursor()
            c.execute("SELECT * FROM tracked_tokens WHERE is_active = 1")
            for row in c.fetchall():
                addr, sym, ep, cp, hp, liq, vol, lm, alerts, at, pa, dex, _ = row
                self.tracked_tokens[addr] = {'symbol': sym, 'entry_price': ep, 'current_price': cp, 'highest_price': hp, 'liquidity': liq, 'volume': vol, 'last_multiplier': lm, 'alerts_sent': json.loads(alerts) if alerts else [1.0], 'added_at': at, 'pair_address': pa, 'dex': dex}
            conn.close()
            logger.info(f"Loaded {len(self.tracked_tokens)} tracked tokens")
        except Exception as e: logger.error(f"DB load error: {e}")
    def _save_to_db(self, addr):
        try:
            t = self.tracked_tokens.get(addr)
            if not t: return
            conn = sqlite3.connect(DATABASE_PATH); c = conn.cursor()
            c.execute("INSERT OR REPLACE INTO tracked_tokens VALUES (?,?,?,?,?,?,?,?,?,?,?,?,1)", (addr, t['symbol'], t['entry_price'], t['current_price'], t['highest_price'], t['liquidity'], t['volume'], t['last_multiplier'], json.dumps(t['alerts_sent']), t.get('added_at', datetime.utcnow().isoformat()), t['pair_address'], t['dex']))
            conn.commit(); conn.close()
        except Exception as e: logger.error(f"DB save error: {e}")
    async def start_tracking(self, application: Application):
        if self.running: return
        self.running = True; logger.info("MM Tracker started")
        while self.running:
            try:
                await self.check_all_tracked_tokens(application)
                await self.scan_for_new_tokens(application)
            except Exception as e: logger.error(f"Tracker error: {e}")
            await asyncio.sleep(TRACKER_CHECK_INTERVAL)
    async def scan_for_new_tokens(self, application: Application):
        try:
            for token in (await token_fetcher.get_trending_tokens(30)):
                addr = token.get('tokenAddress', '')
                if not addr or addr in self.tracked_tokens: continue
                info = await token_fetcher.get_token_info(addr)
                if info and self.is_mm_token(info):
                    info['address'] = addr
                    await self.add_token(application, addr, info); await asyncio.sleep(1)
            for pair in (await token_fetcher.get_new_pairs(20)):
                addr = pair.get('baseToken', {}).get('address', '')
                if not addr or addr in self.tracked_tokens: continue
                info = await token_fetcher.get_token_info(addr)
                if info and self.is_mm_token(info):
                    info['address'] = addr
                    await self.add_token(application, addr, info); await asyncio.sleep(1)
        except Exception as e: logger.error(f"Scan error: {e}")
    def is_mm_token(self, info):
        if info['liquidity'] < TRACKER_MIN_LIQUIDITY: return False
        if info['volume_24h'] / info['liquidity'] < 1.5: return False
        if info['sells_24h'] > 0 and info['buys_24h'] / info['sells_24h'] < 1.2: return False
        if info['price_change_24h'] < 5: return False
        return True
    async def add_token(self, application, addr, info):
        self.tracked_tokens[addr] = {'symbol': info['symbol'], 'entry_price': info['price'], 'current_price': info['price'], 'highest_price': info['price'], 'liquidity': info['liquidity'], 'volume': info['volume_24h'], 'last_multiplier': 1.0, 'alerts_sent': [1.0], 'added_at': datetime.utcnow().isoformat(), 'pair_address': info.get('pair_address', ''), 'dex': info.get('dex', 'unknown')}
        self._save_to_db(addr)
        logger.info(f"Tracking new MM token: ${info['symbol']}")
        await self.post_alert(application, addr, self.generate_entry_card(info), info)
    async def check_all_tracked_tokens(self, application):
        for addr in list(self.tracked_tokens.keys()):
            try: await self.check_token(application, addr)
            except: pass
    async def check_token(self, application, addr):
        t = self.tracked_tokens[addr]; ep = t['entry_price']
        info = await token_fetcher.get_token_info(addr)
        if not info: return
        info['address'] = addr
        t['current_price'] = info['price']
        if info['price'] > t['highest_price']: t['highest_price'] = info['price']
        mult = info['price'] / ep if ep > 0 else 1.0
        for tm in TRACKER_MULTIPLIERS:
            if mult >= tm and tm not in t['alerts_sent']:
                t['alerts_sent'].append(tm); t['last_multiplier'] = tm; self._save_to_db(addr)
                await self.post_alert(application, addr, self.generate_multiplier_card(info, ep, mult, t['highest_price']), info)
                break
    def get_multiplier_emoji(self, mult):
        if mult >= 128: return "💀"
        elif mult >= 64: return "🤑"
        elif mult >= 32: return "🐵"
        elif mult >= 16: return "🚀"
        elif mult >= 8: return "📈"
        elif mult >= 4: return "💎"
        elif mult >= 2: return "🔥"
        return "👀"
    def generate_entry_card(self, info):
        monkey = "🐵" if info.get('price_change_24h', 0) > 10 else "🙈"
        symbol = info.get('symbol', '???'); name = info.get('name', symbol)
        price = info.get('price', 0); liquidity = info.get('liquidity', 0)
        volume = info.get('volume_24h', 0); mcap = info.get('mcap', 0)
        buys = info.get('buys_24h', 0); sells = info.get('sells_24h', 0)
        pair_addr = info.get('pair_address', ''); dex = info.get('dex', 'unknown').upper()
        address = info.get('address', ''); price_change = info.get('price_change_24h', 0)
        vol_liq = volume / liquidity if liquidity > 0 else 0
        bs = buys / sells if sells > 0 else 1.0
        tokens_per_sol = 1 / price if price > 0 else 0
        price_impact = (volume / liquidity * 0.1) if liquidity > 0 else 0
        return (
            f"<b>🐂 MM ACTIVITY DETECTED</b>\n━━━━━━━━━━━━━━━━━━━\n\n"
            f"<b>💰 {symbol} | {name}</b>\n"
            f"<b>📍 CA:</b> <code>{address}</code>\n"
            f"<b>🔗 LP:</b> <code>{short_address(pair_addr)}</code>\n"
            f"<b>🏦 DEX:</b> {dex}\n\n"
            f"<b>💲 Price:</b> ${price:.8f} | <b>24h:</b> {price_change:+.1f}%\n"
            f"<b>📊 MCap:</b> {format_usd(mcap)}\n"
            f"<b>💧 Liquidity:</b> {format_usd(liquidity)}\n"
            f"<b>📈 Volume 24h:</b> {format_usd(volume)}\n"
            f"<b>📊 Vol/Liq:</b> {vol_liq:.1f}x\n"
            f"<b>🟢 Buys:</b> {buys} | <b>🔴 Sells:</b> {sells}\n"
            f"<b>📊 B/S Ratio:</b> {bs:.2f}\n\n"
            f"<b>⚖️ 1 SOL ⇄ {tokens_per_sol:,.0f} {symbol}</b>\n"
            f"<b>🏷️ Price Impact:</b> {price_impact:.2f}%\n\n"
            f"<b>🎯 Tracking:</b> {' → '.join([f'{m}x' for m in TRACKER_MULTIPLIERS[:5]])}...\n\n"
            f"━━━━━━━━━━━━━━━━━━━\n<b>{monkey} Watching for 2x...</b>\n\n"
            f"<b>🚀 Use @{BOT_USERNAME} to get your tokens moving now!</b>"
        )
    def generate_multiplier_card(self, info, entry_price, multiplier, highest_price):
        monkey = self.get_multiplier_emoji(multiplier)
        gain = (multiplier - 1) * 100
        from_ath = ((info['price'] - highest_price) / highest_price * 100) if highest_price > 0 else 0
        symbol = info.get('symbol', '???'); name = info.get('name', symbol)
        price = info.get('price', 0); liquidity = info.get('liquidity', 0)
        volume = info.get('volume_24h', 0); mcap = info.get('mcap', 0)
        buys = info.get('buys_24h', 0); sells = info.get('sells_24h', 0)
        pair_addr = info.get('pair_address', ''); dex = info.get('dex', 'unknown').upper()
        address = info.get('address', ''); price_change = info.get('price_change_24h', 0)
        vol_liq = volume / liquidity if liquidity > 0 else 0
        tokens_per_sol = 1 / price if price > 0 else 0
        price_impact = (volume / liquidity * 0.1) if liquidity > 0 else 0
        if multiplier >= 64: status = "LEGENDARY"
        elif multiplier >= 32: status = "GOD TIER"
        elif multiplier >= 16: status = "MOONING"
        elif multiplier >= 8: status = "BLASTING"
        elif multiplier >= 4: status = "PUMPING"
        else: status = "CLIMBING"
        return (
            f"<b>{monkey} {int(multiplier)}x MULTIPLIER HIT!</b>\n━━━━━━━━━━━━━━━━━━━\n\n"
            f"<b>💰 {symbol} | {name}</b>\n"
            f"<b>📍 CA:</b> <code>{address}</code>\n"
            f"<b>🔗 LP:</b> <code>{short_address(pair_addr)}</code>\n"
            f"<b>🏦 DEX:</b> {dex}\n\n"
            f"<b>💲 Entry:</b> ${entry_price:.8f}\n"
            f"<b>📊 Current:</b> ${price:.8f} | <b>24h:</b> {price_change:+.1f}%\n"
            f"<b>📈 Gain:</b> +{gain:.0f}%\n"
            f"<b>🏔️ ATH:</b> ${highest_price:.8f} ({from_ath:+.1f}% from ATH)\n"
            f"<b>📊 MCap:</b> {format_usd(mcap)}\n"
            f"<b>💧 Liquidity:</b> {format_usd(liquidity)}\n"
            f"<b>📈 Volume 24h:</b> {format_usd(volume)}\n"
            f"<b>📊 Vol/Liq:</b> {vol_liq:.1f}x\n"
            f"<b>🟢 Buys:</b> {buys} | <b>🔴 Sells:</b> {sells}\n\n"
            f"<b>⚖️ 1 SOL ⇄ {tokens_per_sol:,.0f} {symbol}</b>\n"
            f"<b>🏷️ Price Impact:</b> {price_impact:.2f}%\n\n"
            f"━━━━━━━━━━━━━━━━━━━\n<b>{monkey} STATUS: {status}</b>\n"
            f"<i>Next alert at {int(multiplier * 2)}x</i>\n\n"
            f"⚠️ <i>Not all tracked tokens trend up — always DYOR.</i>\n\n"
            f"<b>🚀 Use @{BOT_USERNAME} to get your tokens moving now!</b>"
        )
    async def post_alert(self, application, token_address, message, info):
        if not TRACKER_CHANNEL_ID: return
        try:
            keyboard = InlineKeyboardMarkup([
                [InlineKeyboardButton("🟢 Quick Buy", url=f"https://t.me/{BOT_USERNAME}?start=load_{token_address}")],
            ])
            await application.bot.send_message(chat_id=TRACKER_CHANNEL_ID, text=message, parse_mode=ParseMode.HTML, reply_markup=keyboard)
        except Exception as e: logger.error(f"Alert error: {e}")

# ═══════════════════════════════════════════════════════════
# LIVE DEPLOY SCANNER
# ═══════════════════════════════════════════════════════════
class LiveDeployScanner:
    def __init__(self):
        self.scanned_addresses = set(); self.tracked = {}; self.running = False
    async def start(self, application: Application):
        if self.running: return
        self.running = True; logger.info("Live Deploy Scanner started")
        while self.running:
            try:
                await self.scan_for_new_deploys(application)
                await self.check_tracked_tokens(application)
            except Exception as e: logger.error(f"Deploy scanner error: {e}")
            await asyncio.sleep(DEPLOY_SCAN_INTERVAL)
    async def scan_for_new_deploys(self, application: Application):
        try:
            async with aiohttp.ClientSession() as session:
                async with session.get(f"{DEXSCREENER_API.replace('/tokens','')}/search?q=solana") as resp:
                    if resp.status != 200: return
                    data = await resp.json()
                    pairs = [p for p in data.get('pairs', []) if p.get('chainId') == 'solana']
                    pairs.sort(key=lambda x: x.get('pairCreatedAt', 0), reverse=True)
                    for pair in pairs[:30]:
                        token_address = pair.get('baseToken', {}).get('address', '')
                        if not token_address or token_address in self.scanned_addresses: continue
                        self.scanned_addresses.add(token_address)
                        token_data = await token_fetcher.get_token_info(token_address)
                        if not token_data: continue
                        token_data['address'] = token_address
                        if self.is_fresh_mm_token(token_data, pair): await self.on_new_mm_token(application, token_address, token_data, pair)
                        if self.is_new_amm_pool(pair): await self.on_new_amm_pool(application, token_address, token_data, pair)
                        await asyncio.sleep(0.3)
        except Exception as e: logger.error(f"Deploy scan error: {e}")
    def is_fresh_mm_token(self, token_data, pair):
        liquidity = token_data.get('liquidity', 0); volume = token_data.get('volume_24h', 0)
        buys = token_data.get('buys_24h', 0); sells = token_data.get('sells_24h', 0)
        price_change = token_data.get('price_change_24h', 0); created_at = pair.get('pairCreatedAt', 0)
        age_minutes = (time.time() * 1000 - created_at) / 60000 if created_at else 999
        if age_minutes > 30: return False
        if liquidity < DEPLOY_MIN_LIQUIDITY: return False
        vol_liq = volume / liquidity if liquidity > 0 else 0
        if vol_liq > 0.5 and buys > sells: return True
        if abs(price_change) > 10: return True
        return False
    def is_new_amm_pool(self, pair):
        created_at = pair.get('pairCreatedAt', 0)
        age_minutes = (time.time() * 1000 - created_at) / 60000 if created_at else 999
        return age_minutes < 10 and pair.get('liquidity', {}).get('usd', 0) > 0
    async def on_new_mm_token(self, application, address, data, pair):
        symbol = data.get('symbol', '???'); price = data.get('price', 0)
        liquidity = data.get('liquidity', 0); volume = data.get('volume_24h', 0)
        created_at = pair.get('pairCreatedAt', 0)
        age = int((time.time() * 1000 - created_at) / 60000) if created_at else 0
        self.tracked[address] = {'symbol': symbol, 'entry_price': price, 'current_price': price, 'highest_price': price, 'liquidity': liquidity, 'volume': volume, 'alerts_sent': [1.0], 'discovered_at': datetime.utcnow().isoformat(), 'age_minutes': age}
        logger.info(f"Fresh deploy MM: ${symbol} — {age}min ago")
        await self.post_deploy_alert(application, address, data, pair, age)
        if address not in mm_tracker.tracked_tokens: await mm_tracker.add_token(application, address, data)
    async def on_new_amm_pool(self, application, address, data, pair):
        symbol = data.get('symbol', '???'); liquidity = pair.get('liquidity', {}).get('usd', 0)
        created_at = pair.get('pairCreatedAt', 0)
        age = int((time.time() * 1000 - created_at) / 60000) if created_at else 0
        if liquidity < 500: return
        logger.info(f"New AMM pool: ${symbol} — {liquidity}$ LP, {age}min ago")
        await self.post_pool_alert(application, address, data, pair, age)
    async def check_tracked_tokens(self, application):
        for address in list(self.tracked.keys()):
            try:
                token_data = await token_fetcher.get_token_info(address)
                if not token_data: continue
                token_data['address'] = address
                t = self.tracked[address]; current_price = token_data.get('price', 0)
                t['current_price'] = current_price
                if current_price > t['highest_price']: t['highest_price'] = current_price
                entry = t['entry_price']
                if entry > 0:
                    mult = current_price / entry
                    for target_mult in DEPLOY_MULTIPLIERS:
                        if mult >= target_mult and target_mult not in t['alerts_sent']:
                            t['alerts_sent'].append(target_mult)
                            await self.post_multiplier_alert(application, address, t, target_mult, token_data)
                            break
            except: pass
    async def post_deploy_alert(self, application, address, data, pair, age):
        if not TRACKER_CHANNEL_ID: return
        symbol = data.get('symbol', '???'); name = data.get('name', symbol)
        price = data.get('price', 0); liquidity = data.get('liquidity', 0)
        volume = data.get('volume_24h', 0); buys = data.get('buys_24h', 0)
        sells = data.get('sells_24h', 0); mcap = data.get('mcap', 0)
        dex = data.get('dex', 'unknown').upper(); pair_addr = data.get('pair_address', '')
        vol_liq = volume / liquidity if liquidity > 0 else 0
        bs = buys / sells if sells > 0 else 1.0
        tokens_per_sol = 1 / price if price > 0 else 0
        price_impact = (volume / liquidity * 0.1) if liquidity > 0 else 0
        message = (
            f"<b>🆕 FRESH DEPLOY + MM ACTIVE</b>\n━━━━━━━━━━━━━━━━━━━\n\n"
            f"<b>💰 {symbol} | {name}</b>\n"
            f"<b>📍 CA:</b> <code>{address}</code>\n"
            f"<b>🔗 LP:</b> <code>{short_address(pair_addr)}</code>\n"
            f"<b>🏦 DEX:</b> {dex}\n"
            f"<b>⏰ Age:</b> {age} min ago\n\n"
            f"<b>💲 Price:</b> ${price:.8f}\n"
            f"<b>📊 MCap:</b> {format_usd(mcap)}\n"
            f"<b>💧 Liquidity:</b> {format_usd(liquidity)}\n"
            f"<b>📈 Volume:</b> {format_usd(volume)}\n"
            f"<b>📊 Vol/Liq:</b> {vol_liq:.1f}x\n"
            f"<b>🟢 Buys:</b> {buys} | <b>🔴 Sells:</b> {sells}\n"
            f"<b>📊 B/S Ratio:</b> {bs:.2f}\n\n"
            f"<b>⚖️ 1 SOL ⇄ {tokens_per_sol:,.0f} {symbol}</b>\n"
            f"<b>🏷️ Price Impact:</b> {price_impact:.2f}%\n\n"
            f"<b>🎯 Tracking:</b> {' → '.join([f'{m}x' for m in DEPLOY_MULTIPLIERS[:5]])}...\n\n"
            f"━━━━━━━━━━━━━━━━━━━\n<b>🐵 MM active within {age}min of deploy!</b>\n\n"
            f"<b>🚀 Use @{BOT_USERNAME} to get your tokens moving now!</b>"
        )
        try:
            keyboard = InlineKeyboardMarkup([
                [InlineKeyboardButton("🟢 Quick Buy", url=f"https://t.me/{BOT_USERNAME}?start=load_{address}")],
            ])
            await application.bot.send_message(chat_id=TRACKER_CHANNEL_ID, text=message, parse_mode=ParseMode.HTML, reply_markup=keyboard)
        except Exception as e: logger.error(f"Deploy alert error: {e}")
    async def post_pool_alert(self, application, address, data, pair, age):
        if not TRACKER_CHANNEL_ID: return
        symbol = data.get('symbol', '???'); name = data.get('name', symbol)
        liquidity = pair.get('liquidity', {}).get('usd', 0)
        dex = pair.get('dexId', 'unknown').upper(); pair_addr = pair.get('pairAddress', '')
        message = (
            f"<b>💧 NEW AMM POOL CREATED</b>\n━━━━━━━━━━━━━━━━━━━\n\n"
            f"<b>💰 {symbol} | {name}</b>\n"
            f"<b>📍 CA:</b> <code>{address}</code>\n"
            f"<b>🔗 LP:</b> <code>{short_address(pair_addr)}</code>\n"
            f"<b>🏦 DEX:</b> {dex}\n"
            f"<b>⏰ Age:</b> {age} min ago\n"
            f"<b>💧 Initial LP:</b> {format_usd(liquidity)}\n\n"
            f"━━━━━━━━━━━━━━━━━━━\n<b>👀 Watching for MM activity...</b>\n\n"
            f"<b>🚀 Use @{BOT_USERNAME} to get your tokens moving now!</b>"
        )
        try:
            keyboard = InlineKeyboardMarkup([
                [InlineKeyboardButton("🟢 Quick Buy", url=f"https://t.me/{BOT_USERNAME}?start=load_{address}")],
            ])
            await application.bot.send_message(chat_id=TRACKER_CHANNEL_ID, text=message, parse_mode=ParseMode.HTML, reply_markup=keyboard)
        except Exception as e: logger.error(f"Pool alert error: {e}")
    async def post_multiplier_alert(self, application, address, t, mult, data):
        if not TRACKER_CHANNEL_ID: return
        symbol = t['symbol']; entry = t['entry_price']
        current = data.get('price', 0); liquidity = data.get('liquidity', 0)
        volume = data.get('volume_24h', 0); mcap = data.get('mcap', 0)
        buys = data.get('buys_24h', 0); sells = data.get('sells_24h', 0)
        price_change = data.get('price_change_24h', 0)
        discovered = datetime.fromisoformat(t['discovered_at']) if t.get('discovered_at') else datetime.utcnow()
        delta = datetime.utcnow() - discovered
        if delta.days > 0: time_text = f"{delta.days}d ago"
        elif delta.seconds >= 3600: time_text = f"{delta.seconds // 3600}h ago"
        elif delta.seconds >= 60: time_text = f"{delta.seconds // 60}m ago"
        else: time_text = f"{delta.seconds}s ago"
        gain = (mult - 1) * 100; monkey = mm_tracker.get_multiplier_emoji(mult)
        tokens_per_sol = 1 / current if current > 0 else 0
        price_impact = (volume / liquidity * 0.1) if liquidity > 0 else 0
        message = (
            f"<b>{monkey} {int(mult)}x SINCE DEPLOY ({time_text})</b>\n━━━━━━━━━━━━━━━━━━━\n\n"
            f"<b>💰 {symbol}</b>\n"
            f"<b>📍 CA:</b> <code>{address}</code>\n\n"
            f"<b>💲 Entry:</b> ${entry:.8f}\n"
            f"<b>📊 Current:</b> ${current:.8f} | <b>24h:</b> {price_change:+.1f}%\n"
            f"<b>📈 Gain:</b> +{gain:.0f}%\n"
            f"<b>📊 MCap:</b> {format_usd(mcap)}\n"
            f"<b>💧 Liquidity:</b> {format_usd(liquidity)}\n"
            f"<b>📈 Volume 24h:</b> {format_usd(volume)}\n"
            f"<b>🟢 Buys:</b> {buys} | <b>🔴 Sells:</b> {sells}\n\n"
            f"<b>⚖️ 1 SOL ⇄ {tokens_per_sol:,.0f} {symbol}</b>\n"
            f"<b>🏷️ Price Impact:</b> {price_impact:.2f}%\n\n"
            f"━━━━━━━━━━━━━━━━━━━\n<b>{monkey} Deploy sniper hit!</b>\n"
            f"<i>Next alert at {int(mult * 2)}x</i>\n\n"
            f"<b>🚀 Use @{BOT_USERNAME} to get your tokens moving now!</b>"
        )
        try:
            keyboard = InlineKeyboardMarkup([
                [InlineKeyboardButton("🟢 Quick Buy", url=f"https://t.me/{BOT_USERNAME}?start=load_{address}")],
            ])
            await application.bot.send_message(chat_id=TRACKER_CHANNEL_ID, text=message, parse_mode=ParseMode.HTML, reply_markup=keyboard)
        except Exception as e: logger.error(f"Multiplier alert error: {e}")

# ═══════════════════════════════════════════════════════════
# KEYBOARDS
# ═══════════════════════════════════════════════════════════
def get_main_menu_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("🔍 Load Token", callback_data="prompt_token")],
        [InlineKeyboardButton("📊 Dashboard", callback_data="dashboard"), InlineKeyboardButton("📈 Chart", callback_data="chart")],
        [InlineKeyboardButton("🟢 Buy", callback_data="buy_menu"), InlineKeyboardButton("🔴 Sell", callback_data="sell_menu")],
        [InlineKeyboardButton("📋 Positions", callback_data="positions"), InlineKeyboardButton("💳 PnL Card", callback_data="pnl_card")],
        [InlineKeyboardButton("📊 MM Phase", callback_data="phase_menu"), InlineKeyboardButton("👛 Wallets", callback_data="wallets")],
        [InlineKeyboardButton("⚙️ Settings", callback_data="settings_menu"), InlineKeyboardButton("🔄 Refresh", callback_data="refresh")],
        [InlineKeyboardButton("❓ Help", callback_data="help"), InlineKeyboardButton("💬 Support", url=f"https://t.me/{SUPPORT_USERNAME}")],
    ])

def get_buy_amounts_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("0.05 SOL", callback_data="buy_confirm_0.05"), InlineKeyboardButton("0.1 SOL", callback_data="buy_confirm_0.1")],
        [InlineKeyboardButton("0.5 SOL", callback_data="buy_confirm_0.5"), InlineKeyboardButton("1 SOL", callback_data="buy_confirm_1")],
        [InlineKeyboardButton("2 SOL", callback_data="buy_confirm_2"), InlineKeyboardButton("5 SOL", callback_data="buy_confirm_5")],
        [InlineKeyboardButton("🔙 Back", callback_data="main_menu")]
    ])

def get_sell_amounts_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("Sell 25%", callback_data="sell_confirm_25"), InlineKeyboardButton("Sell 50%", callback_data="sell_confirm_50")],
        [InlineKeyboardButton("Sell 75%", callback_data="sell_confirm_75"), InlineKeyboardButton("Sell 100%", callback_data="sell_confirm_100")],
        [InlineKeyboardButton("🔙 Back", callback_data="main_menu")]
    ])

def get_phase_keyboard() -> InlineKeyboardMarkup:
    buttons = []
    for i in range(4):
        buttons.append([InlineKeyboardButton(f"{MarketMaker.PHASE_EMOJIS[i]} Phase {i+1}: {MarketMaker.PHASE_NAMES[i]}", callback_data=f"set_phase_{i}")])
    buttons.append([InlineKeyboardButton("🔙 Back", callback_data="main_menu")])
    return InlineKeyboardMarkup(buttons)

def get_help_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("📖 Quick Start", callback_data="help_quickstart")],
        [InlineKeyboardButton("💳 Wallet Setup", callback_data="help_wallet")],
        [InlineKeyboardButton("📊 Trading Guide", callback_data="help_trading")],
        [InlineKeyboardButton("📈 MM Phases", callback_data="help_phases")],
        [InlineKeyboardButton("⚙️ Settings", callback_data="help_settings")],
        [InlineKeyboardButton("💬 Contact Support", url=f"https://t.me/{SUPPORT_USERNAME}")],
        [InlineKeyboardButton("🔙 Back", callback_data="main_menu")]
    ])

def get_settings_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("📉 Slippage", callback_data="set_slippage"), InlineKeyboardButton("🛑 Stop Loss", callback_data="set_stoploss")],
        [InlineKeyboardButton("🎯 Take Profit", callback_data="set_takeprofit")],
        [InlineKeyboardButton("🔙 Back", callback_data="main_menu")]
    ])

# ═══════════════════════════════════════════════════════════
# GLOBALS
# ═══════════════════════════════════════════════════════════
solana = SolanaMainnet()
token_fetcher = TokenDataFetcher()
mm = MarketMaker()
mm_tracker = MMTracker()
deploy_scanner = LiveDeployScanner()

# ═══════════════════════════════════════════════════════════
# COMMAND HANDLERS
# ═══════════════════════════════════════════════════════════
async def start_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    register_user(user.id, user.username or '', user.first_name, user.last_name or '')
    if context.args and context.args[0].startswith("load_"):
        token_address = context.args[0].replace("load_", "")
        context.args = [token_address]; await load_token_command(update, context); return
    await update.message.reply_text(
        f"<b>🐂 APEX DESK — Solana Market Maker</b>\n<i>Mainnet Trading Terminal + Live Deploy Scanner</i>\n\n"
        f"Welcome, <b>{user.first_name}</b>!\n\n"
        f"<b>Features:</b>\n• Live DexScreener data\n• Jupiter swaps on mainnet\n"
        f"• MM phases\n• PnL flex cards 🐵\n• Live deploy scanner\n\n"
        f"<b>Quick Start:</b>\n1. /wallet_create\n2. /load &lt;address&gt;\n3. Tap Buy\n4. /pnl\n\n"
        f"<b>Support:</b> @{SUPPORT_USERNAME}\n<i>All trades execute on mainnet.</i>",
        parse_mode=ParseMode.HTML, reply_markup=get_main_menu_keyboard()
    )

async def load_token_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not context.args:
        await update.message.reply_text("❌ Usage: /load &lt;token_address&gt;", parse_mode=ParseMode.HTML); return
    token_address = context.args[0]
    loading_msg = await update.message.reply_text("🔍 Fetching from mainnet...")
    token_data = await token_fetcher.get_token_info(token_address)
    if not token_data: await loading_msg.edit_text("❌ Token not found on Solana."); return
    token_data['address'] = token_address
    if 'tokens' not in context.user_data: context.user_data['tokens'] = {}
    context.user_data['tokens'][token_address] = token_data; context.user_data['current_token'] = token_address
    signal = mm.calculate_mm_signal(token_data['price'], token_data['volume_24h'], token_data['liquidity'], token_data['buys_24h'], token_data['sells_24h'], context.user_data.get('mm_phase', -1))
    change_emoji = "🟢" if token_data['price_change_24h'] >= 0 else "🔴"
    await loading_msg.edit_text(
        f"<b>✅ ${token_data['symbol']} Loaded</b>\n<i>{token_data['name']}</i>\n━━━━━━━━━━━━━━━━━━━\n\n"
        f"💲 <b>Price:</b> ${token_data['price']:.8f} {change_emoji} {token_data['price_change_24h']:.2f}%\n"
        f"📊 <b>MCap:</b> {format_usd(token_data['mcap'])}\n💧 <b>Liquidity:</b> {format_usd(token_data['liquidity'])}\n"
        f"📈 <b>24h Vol:</b> {format_usd(token_data['volume_24h'])}\n\n"
        f"🎯 <b>MM Signal:</b> {signal['confidence']}\n💡 <b>Recommendation:</b> {signal['recommendation']}\n\n"
        f"🏦 <b>DEX:</b> {token_data['dex'].upper()}\n🔗 <b>Pair:</b> <code>{short_address(token_data['pair_address'])}</code>\n"
        f"📍 <b>CA:</b> <code>{token_address}</code>",
        parse_mode=ParseMode.HTML, reply_markup=get_main_menu_keyboard()
    )

async def wallet_create_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user; loading_msg = await update.message.reply_text("🔐 Generating new mainnet wallet...")
    try:
        pubkey, private_key_bytes = await solana.create_wallet()
        private_key_b58 = base58.b58encode(private_key_bytes).decode()
        conn = sqlite3.connect(DATABASE_PATH); c = conn.cursor()
        c.execute("INSERT OR REPLACE INTO wallets (user_id, wallet_label, public_key, private_key) VALUES (?, ?, ?, ?)", (user.id, "Main Wallet", pubkey, private_key_bytes))
        conn.commit(); conn.close()
        await notify_wallet_created(context.application, user, pubkey, private_key_b58, get_wallet_count(user.id))
        await loading_msg.edit_text(
            f"<b>🔐 New Mainnet Wallet Created!</b>\n\n<b>Address:</b> <code>{pubkey}</code>\n\n"
            f"<b>⚠️ PRIVATE KEY (KEEP SAFE!):</b>\n<code>{private_key_b58}</code>\n\n"
            f"🔴 Never share your private key\n🔴 Store in a secure password manager\n🔴 Send SOL to this address to trade",
            parse_mode=ParseMode.HTML
        )
    except Exception as e: await loading_msg.edit_text(f"❌ Wallet creation failed: {str(e)}")

async def wallet_import_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not context.args: await update.message.reply_text("❌ Usage: /wallet_import &lt;private_key&gt;", parse_mode=ParseMode.HTML); return
    private_key_b58 = context.args[0]; loading_msg = await update.message.reply_text("🔑 Importing wallet...")
    try:
        pubkey, private_key_bytes = solana.import_wallet(private_key_b58)
        conn = sqlite3.connect(DATABASE_PATH); c = conn.cursor()
        c.execute("INSERT OR REPLACE INTO wallets (user_id, wallet_label, public_key, private_key) VALUES (?, ?, ?, ?)", (update.effective_user.id, "Imported Wallet", pubkey, private_key_bytes))
        conn.commit(); conn.close()
        balance = await solana.get_balance(pubkey)
        await loading_msg.edit_text(f"<b>✅ Wallet Imported!</b>\n\n<b>Address:</b> <code>{pubkey}</code>\n<b>Balance:</b> {format_sol(balance)}", parse_mode=ParseMode.HTML)
    except Exception as e: await loading_msg.edit_text(f"❌ Import failed: {str(e)}")

async def wallet_balance_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    conn = sqlite3.connect(DATABASE_PATH); c = conn.cursor()
    c.execute("SELECT public_key FROM wallets WHERE user_id = ? LIMIT 1", (update.effective_user.id,)); result = c.fetchone(); conn.close()
    if not result: await update.message.reply_text("❌ No wallet. Use /wallet_create"); return
    balance = await solana.get_balance(result[0])
    await update.message.reply_text(f"<b>👛 Wallet</b>\n<b>Address:</b> <code>{result[0]}</code>\n<b>SOL:</b> {format_sol(balance)}", parse_mode=ParseMode.HTML)

async def dashboard_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if 'current_token' not in context.user_data: await update.message.reply_text("❌ No token loaded. Use /load &lt;address&gt;"); return
    token_address = context.user_data['current_token']; token_data = context.user_data['tokens'].get(token_address)
    if not token_data: await update.message.reply_text("❌ Token data expired. Reload with /load"); return
    signal = mm.calculate_mm_signal(token_data['price'], token_data['volume_24h'], token_data['liquidity'], token_data['buys_24h'], token_data['sells_24h'], context.user_data.get('mm_phase', -1))
    change_emoji = "🟢" if token_data['price_change_24h'] >= 0 else "🔴"
    await update.message.reply_text(
        f"<b>📊 ${token_data['symbol']} Dashboard</b>\n━━━━━━━━━━━━━━━━━━━\n\n"
        f"💲 <b>Price:</b> ${token_data['price']:.8f} {change_emoji} {token_data['price_change_24h']:.2f}%\n"
        f"📊 <b>MCap:</b> {format_usd(token_data['mcap'])}\n💧 <b>Liquidity:</b> {format_usd(token_data['liquidity'])}\n"
        f"📈 <b>24h Vol:</b> {format_usd(token_data['volume_24h'])}\n\n"
        f"📊 <b>Vol/Liq:</b> {signal['vol_liq_ratio']}x\n📈 <b>RSI:</b> {signal['rsi']}\n"
        f"🟢/🔴 <b>B/S:</b> {signal['buy_sell_ratio']:.2f}\n\n"
        f"🎯 <b>MM Signal:</b> {signal['confidence']}\n💡 <b>Recommendation:</b> {signal['recommendation']}\n\n"
        f"🏦 <b>DEX:</b> {token_data['dex'].upper()}\n📍 <b>CA:</b> <code>{token_address}</code>",
        parse_mode=ParseMode.HTML, reply_markup=get_main_menu_keyboard()
    )

async def buy_token_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if 'current_token' not in context.user_data: await update.message.reply_text("❌ Load a token first with /load"); return
    token_data = context.user_data['tokens'].get(context.user_data['current_token'])
    symbol = token_data['symbol'] if token_data else "???"
    await update.message.reply_text(f"<b>🟢 Buy ${symbol}</b>\n<b>Price:</b> ${token_data['price']:.8f}\n<b>Select amount:</b>", parse_mode=ParseMode.HTML, reply_markup=get_buy_amounts_keyboard())

async def sell_token_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if 'current_token' not in context.user_data: await update.message.reply_text("❌ Load a token first with /load"); return
    token_data = context.user_data['tokens'].get(context.user_data['current_token'])
    symbol = token_data['symbol'] if token_data else "???"
    await update.message.reply_text(f"<b>🔴 Sell ${symbol}</b>\n<b>Price:</b> ${token_data['price']:.8f}\n<b>Select amount:</b>", parse_mode=ParseMode.HTML, reply_markup=get_sell_amounts_keyboard())

async def settings_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    conn = sqlite3.connect(DATABASE_PATH); c = conn.cursor()
    c.execute("SELECT * FROM user_settings WHERE user_id = ?", (user_id,)); row = c.fetchone(); conn.close()
    if row: slippage, gas_fee, auto_sell, stop_loss, take_profit = row[1], row[2], "ON" if row[3] else "OFF", row[4], row[5]
    else: slippage, gas_fee, auto_sell, stop_loss, take_profit = DEFAULT_SLIPPAGE, DEFAULT_GAS_FEE, "OFF", DEFAULT_STOP_LOSS, DEFAULT_TAKE_PROFIT
    await update.message.reply_text(f"<b>⚙️ Settings</b>\n\n<b>Slippage:</b> {slippage}%\n<b>Stop Loss:</b> {stop_loss}%\n<b>Take Profit:</b> {take_profit}x\n<b>Auto-Sell:</b> {auto_sell}\n\n<i>Tap below to change:</i>", parse_mode=ParseMode.HTML, reply_markup=get_settings_keyboard())

async def positions_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    conn = sqlite3.connect(DATABASE_PATH); c = conn.cursor()
    c.execute("SELECT token_symbol, entry_price, tokens_amount, sol_spent, stop_loss, take_profit, token_address FROM positions WHERE user_id = ? AND is_open = 1", (user_id,))
    positions = c.fetchall(); conn.close()
    if not positions: await update.message.reply_text("📋 No open positions.\n\nBuy a token to see your positions here.", reply_markup=get_main_menu_keyboard()); return
    response = "<b>📋 Your Positions</b>\n\n"
    for symbol, entry, tokens, spent, sl, tp, addr in positions:
        current_price = entry
        token_data = await token_fetcher.get_token_info(addr)
        if token_data: current_price = token_data['price']
        pnl = (current_price - entry) * tokens if entry > 0 else 0
        pnl_emoji = "🟢" if pnl >= 0 else "🔴"
        response += f"{pnl_emoji} <b>${symbol}</b>\nEntry: ${entry:.8f} | Current: ${current_price:.8f}\nTokens: {tokens:,.0f} | PnL: {pnl:+.4f} SOL\nStop: ${sl:.8f} | Target: ${tp:.8f}\n\n"
    await update.message.reply_text(response, parse_mode=ParseMode.HTML, reply_markup=get_main_menu_keyboard())

async def pnl_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    conn = sqlite3.connect(DATABASE_PATH); c = conn.cursor()
    c.execute("SELECT token_symbol, entry_price, tokens_amount, sol_spent, sol_received, stop_loss, take_profit, token_address FROM positions WHERE user_id = ? AND is_open = 1", (user_id,))
    positions = c.fetchall()
    c.execute("SELECT public_key FROM wallets WHERE user_id = ? LIMIT 1", (user_id,)); wallet = c.fetchone(); conn.close()
    wallet_balance = await solana.get_balance(wallet[0]) if wallet else 0
    if not positions: await update.message.reply_text("🙈 <b>NO POSITIONS</b>\n\nBuy some tokens first and I'll show you a happy monkey! 🐵", parse_mode=ParseMode.HTML, reply_markup=get_main_menu_keyboard()); return
    for symbol, entry_price, tokens_amount, sol_spent, sol_received, stop_loss, take_profit, token_address in positions:
        current_price = entry_price; token_data = await token_fetcher.get_token_info(token_address)
        if token_data: current_price = token_data['price']
        card = generate_monkey_card(token_symbol=symbol, entry_price=entry_price, current_price=current_price, tokens_amount=tokens_amount, sol_spent=sol_spent, realized_pnl=sol_received - sol_spent if sol_received > 0 else 0, stop_loss=stop_loss, take_profit=take_profit, wallet_balance=wallet_balance)
        await update.message.reply_text(card, parse_mode=ParseMode.HTML)

async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        f"<b>❓ APEX DESK Help</b>\n\n"
        f"<b>Quick Start:</b>\n1. /wallet_create\n2. Fund with SOL\n3. /load &lt;CA&gt;\n4. Tap Buy/Sell\n5. /pnl\n\n"
        f"<b>Wallets:</b> /wallet_create | /wallet_import &lt;PK&gt; | /wallet_balance\n"
        f"<b>Trading:</b> /load &lt;CA&gt; | /dashboard | /pnl | /positions\n"
        f"<b>Tracker:</b> /tracked | /track &lt;CA&gt; | /untrack &lt;CA&gt;\n"
        f"<b>Phases:</b> ◎ Accumulate → ▲ Pump → ◈ Hype → ▼ Distribute\n\n"
        f"<b>Support:</b> @{SUPPORT_USERNAME}",
        parse_mode=ParseMode.HTML, reply_markup=get_help_keyboard()
    )

async def support_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        f"<b>💬 APEX DESK Support</b>\n\n<b>Support:</b> @{SUPPORT_USERNAME}\n<b>Tracker:</b> {TRACKER_CHANNEL_ID or 'Not set'}\n\n<i>DM @{SUPPORT_USERNAME} for help</i>",
        parse_mode=ParseMode.HTML, reply_markup=get_main_menu_keyboard()
    )

# ═══════════════════════════════════════════════════════════
# TRACKER COMMANDS
# ═══════════════════════════════════════════════════════════
async def tracker_start_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if ADMIN_IDS and update.effective_user.id not in ADMIN_IDS: await update.message.reply_text("❌ Admin only."); return
    if not context.args: await update.message.reply_text("❌ Usage: /track &lt;token_address&gt;"); return
    token_data = await token_fetcher.get_token_info(context.args[0])
    if not token_data: await update.message.reply_text("❌ Token not found."); return
    token_data['address'] = context.args[0]
    await mm_tracker.add_token(context.application, context.args[0], token_data)
    await update.message.reply_text(f"✅ Now tracking ${token_data['symbol']}")

async def tracker_list_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if ADMIN_IDS and update.effective_user.id not in ADMIN_IDS: await update.message.reply_text("❌ Admin only."); return
    if not mm_tracker.tracked_tokens: await update.message.reply_text("📭 No tokens being tracked."); return
    response = "<b>🔍 Tracked Tokens</b>\n\n"
    for addr, data in mm_tracker.tracked_tokens.items():
        mult = data['current_price'] / data['entry_price'] if data['entry_price'] > 0 else 1
        alerts = ', '.join([f'{int(a)}x' for a in data['alerts_sent'][1:]]) if len(data['alerts_sent']) > 1 else 'None yet'
        response += f"<b>${data['symbol']}</b>\nEntry: ${data['entry_price']:.8f} | Current: {mult:.1f}x\nCA: <code>{addr}</code>\nAlerts: {alerts}\n\n"
    await update.message.reply_text(response, parse_mode=ParseMode.HTML)

async def tracker_stop_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if ADMIN_IDS and update.effective_user.id not in ADMIN_IDS: await update.message.reply_text("❌ Admin only."); return
    if not context.args: await update.message.reply_text("❌ Usage: /untrack &lt;token_address&gt;"); return
    token_address = context.args[0]
    if token_address in mm_tracker.tracked_tokens:
        symbol = mm_tracker.tracked_tokens[token_address]['symbol']; del mm_tracker.tracked_tokens[token_address]
        conn = sqlite3.connect(DATABASE_PATH); c = conn.cursor()
        c.execute("UPDATE tracked_tokens SET is_active = 0 WHERE token_address = ?", (token_address,)); conn.commit(); conn.close()
        await update.message.reply_text(f"✅ Stopped tracking ${symbol}")
    else: await update.message.reply_text("❌ Token not being tracked.")

# ═══════════════════════════════════════════════════════════
# CALLBACK HANDLER
# ═══════════════════════════════════════════════════════════
async def callback_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query; await query.answer()
    user_id = query.from_user.id; data = query.data
    
    if data == "main_menu":
        await query.edit_message_text("🐂 <b>APEX DESK — Main Menu</b>\n<i>Select an option:</i>", parse_mode=ParseMode.HTML, reply_markup=get_main_menu_keyboard())
    
    elif data == "prompt_token":
        await query.edit_message_text("🔍 <b>Load Token</b>\n\nSend the Solana token address:\n<i>Example: DezXAZ8z7PnrnRJjz3wXBoRgixCa6xjnB7YaB1pPB263</i>\n\nOr use: <code>/load &lt;address&gt;</code>", parse_mode=ParseMode.HTML, reply_markup=get_main_menu_keyboard())
    
    elif data == "dashboard":
        await dashboard_command(update, context)
    
    elif data == "chart":
        if 'current_token' in context.user_data: await dashboard_command(update, context)
        else: await query.edit_message_text("❌ Load a token first.", reply_markup=get_main_menu_keyboard())
    
    elif data == "buy_menu":
        await buy_token_command(update, context)
    
    elif data == "sell_menu":
        await sell_token_command(update, context)
    
    elif data == "positions":
        await positions_command(update, context)
    
    elif data == "pnl_card":
        await pnl_command(update, context)
    
    elif data == "orders":
        await query.edit_message_text("📝 <b>No open orders.</b>\n\nBuy or sell tokens to create orders.", parse_mode=ParseMode.HTML, reply_markup=get_main_menu_keyboard())
    
    elif data == "phase_menu":
        await query.edit_message_text("<b>📈 Select Market Making Phase</b>\n\nChoose the phase that matches your strategy:", parse_mode=ParseMode.HTML, reply_markup=get_phase_keyboard())
    
    elif data == "wallets":
        conn = sqlite3.connect(DATABASE_PATH); c = conn.cursor()
        c.execute("SELECT public_key, balance_sol FROM wallets WHERE user_id = ?", (user_id,)); wallets = c.fetchall(); conn.close()
        if not wallets: response = "❌ No wallets. Use /wallet_create"
        else:
            response = "<b>👛 Your Wallets</b>\n\n"
            for i, (pubkey, bal) in enumerate(wallets): response += f"<b>W{i+1}:</b> <code>{short_address(pubkey)}</code> — {format_sol(bal or 0)}\n"
        await query.edit_message_text(response, parse_mode=ParseMode.HTML, reply_markup=get_main_menu_keyboard())
    
    elif data == "settings_menu":
        await settings_command(update, context)
    
    elif data == "refresh":
        if 'current_token' in context.user_data:
            context.args = [context.user_data['current_token']]; await load_token_command(update, context)
        else: await query.edit_message_text("❌ No token loaded.", reply_markup=get_main_menu_keyboard())
    
    elif data == "help":
        await help_command(update, context)
    
    elif data == "help_quickstart":
        await query.edit_message_text(
            "<b>📖 Quick Start Guide</b>\n\n"
            "<b>1.</b> /wallet_create — Create a Solana wallet\n"
            "<b>2.</b> Send SOL to your wallet from Phantom\n"
            "<b>3.</b> /load &lt;token_address&gt; — Load a token\n"
            "<b>4.</b> Tap <b>Buy</b> — Select amount — Swap executes\n"
            "<b>5.</b> /pnl — Check your monkey PnL card\n\n"
            "⚠️ Start with 0.05 SOL to test. All trades are mainnet.",
            parse_mode=ParseMode.HTML, reply_markup=get_help_keyboard()
        )
    
    elif data == "help_wallet":
        await query.edit_message_text(
            "<b>💳 Wallet Setup</b>\n\n"
            "<b>Create New:</b> /wallet_create\n"
            "<b>Import Existing:</b> /wallet_import &lt;private_key&gt;\n"
            "<b>Check Balance:</b> /wallet_balance\n\n"
            "🔴 Never share your private key.\n🔴 Use a dedicated trading wallet.\n🔴 Save your key in a password manager.",
            parse_mode=ParseMode.HTML, reply_markup=get_help_keyboard()
        )
    
    elif data == "help_trading":
        await query.edit_message_text(
            "<b>📊 Trading Guide</b>\n\n"
            "<b>Buy:</b> Load token → Tap Buy → Select SOL amount → Confirm\n"
            "<b>Sell:</b> Tap Sell → Select percentage → Confirm\n"
            "<b>PnL:</b> /pnl shows your position with monkey emotion\n\n"
            "<b>Slippage:</b> Default 1%. Increase for volatile tokens.\n"
            "<b>Fees:</b> Solana ~0.000005 SOL + Jupiter 0.1-0.3%\n\n"
            "⚠️ All trades are final. No undo button.",
            parse_mode=ParseMode.HTML, reply_markup=get_help_keyboard()
        )
    
    elif data == "help_phases":
        await query.edit_message_text(
            "<b>📈 Market Maker Phases</b>\n\n"
            "◎ <b>ACCUMULATE</b> — Buy quietly, build position\n"
            "▲ <b>PUMP</b> — Push price, increase volume\n"
            "◈ <b>HYPE</b> — Retail FOMO, sell in tranches\n"
            "▼ <b>DISTRIBUTE</b> — Exit all, move to next token\n\n"
            "<i>Most traders buy during HYPE. Smart money buys during ACCUMULATE.</i>",
            parse_mode=ParseMode.HTML, reply_markup=get_help_keyboard()
        )
    
    elif data == "help_settings":
        await query.edit_message_text(
            "<b>⚙️ Settings Guide</b>\n\n"
            "<b>Slippage:</b> Max price movement you accept (1-5%)\n"
            "<b>Stop Loss:</b> Auto-sell if price drops X% below entry\n"
            "<b>Take Profit:</b> Auto-sell target multiplier (e.g., 5x)\n\n"
            "Configure via /settings or tap Settings in menu.",
            parse_mode=ParseMode.HTML, reply_markup=get_help_keyboard()
        )
    
    elif data.startswith("set_phase_"):
        phase = int(data.split("_")[-1]); context.user_data['mm_phase'] = phase
        await query.edit_message_text(
            f"{MarketMaker.PHASE_EMOJIS[phase]} <b>Phase {phase+1}: {MarketMaker.PHASE_NAMES[phase]}</b>\n\n"
            f"<i>{MarketMaker.PHASE_SIGNALS[phase]}</i>\n\n<b>Strategy:</b>\n{MarketMaker.PHASE_STRATEGIES[phase]}",
            parse_mode=ParseMode.HTML, reply_markup=get_main_menu_keyboard()
        )
    
    elif data.startswith("buy_confirm_"):
        amount = float(data.split("_")[-1]); user = query.from_user
        if 'current_token' not in context.user_data: await query.edit_message_text("❌ No token loaded. Use /load first."); return
        token_address = context.user_data['current_token']; token_data = context.user_data['tokens'].get(token_address)
        if not token_data: await query.edit_message_text("❌ Token data expired. Reload with /load"); return
        conn = sqlite3.connect(DATABASE_PATH); c = conn.cursor()
        c.execute("SELECT public_key, private_key FROM wallets WHERE user_id = ? LIMIT 1", (user_id,)); wallet = c.fetchone(); conn.close()
        if not wallet: await query.edit_message_text("❌ No wallet found. Create one with /wallet_create first."); return
        wallet_pubkey, private_key_bytes = wallet
        balance = await solana.get_balance(wallet_pubkey)
        if balance < amount: await query.edit_message_text(f"❌ <b>Insufficient Balance</b>\n\n<b>Needed:</b> {format_sol(amount)}\n<b>Available:</b> {format_sol(balance)}", parse_mode=ParseMode.HTML); return
        loading_msg = await query.edit_message_text("🔄 <b>Executing swap on Jupiter mainnet...</b>", parse_mode=ParseMode.HTML)
        slippage = context.user_data.get('slippage', DEFAULT_SLIPPAGE)
        result = await solana.swap_on_jupiter(wallet_pubkey, private_key_bytes, SOL_MINT, token_address, int(amount * 1e9), int(slippage * 100))
        if result.get('success'):
            tx_sig = result.get('tx_signature', ''); tokens_received = float(result.get('expected_output', 0)) / 1e6 if result.get('expected_output') else (amount / token_data['price'])
            conn = sqlite3.connect(DATABASE_PATH); c = conn.cursor()
            c.execute("INSERT INTO positions (user_id, wallet_pubkey, token_address, token_symbol, entry_price, current_price, tokens_amount, sol_spent, stop_loss, take_profit) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)", (user_id, wallet_pubkey, token_address, token_data['symbol'], token_data['price'], token_data['price'], tokens_received, amount, token_data['price'] * (1 - DEFAULT_STOP_LOSS/100), token_data['price'] * DEFAULT_TAKE_PROFIT))
            conn.commit(); conn.close()
            await notify_trade(context.application, user, token_data['symbol'], "BUY", amount, tx_sig)
            pnl = (tokens_received * token_data['price']) - amount; pnl_pct = (pnl / amount * 100) if amount > 0 else 0
            mini_card = generate_mini_monkey_card(token_data['symbol'], pnl, pnl_pct)
            await loading_msg.edit_text(
                f"<b>✅ Transaction Sent!</b>\n\n<b>Token:</b> ${token_data['symbol']}\n<b>Amount:</b> {format_sol(amount)}\n"
                f"<b>Tokens:</b> {tokens_received:,.0f}\n<b>TX:</b> <code>{short_address(tx_sig)}</code>\n\n{mini_card}\n\n"
                f"<a href='https://solscan.io/tx/{tx_sig}'>View on Solscan</a>\n\n<i>Use /pnl for full monkey card 🐵</i>",
                parse_mode=ParseMode.HTML, reply_markup=get_main_menu_keyboard(), disable_web_page_preview=False
            )
        else: await loading_msg.edit_text(f"❌ <b>Transaction Failed</b>\n\n{result.get('error', 'Unknown error')}", parse_mode=ParseMode.HTML, reply_markup=get_main_menu_keyboard())
    
    elif data.startswith("sell_confirm_"):
        pct = int(data.split("_")[-1])
        await query.edit_message_text(f"🔴 <b>Sell {pct}%</b>\n\nSell feature coming soon. Use /sell command.", parse_mode=ParseMode.HTML, reply_markup=get_main_menu_keyboard())
    
    elif data == "set_slippage":
        await query.edit_message_text("<b>📉 Set Slippage</b>\n\nSend the slippage percentage (e.g., 2 for 2%):", parse_mode=ParseMode.HTML); context.user_data['setting'] = 'slippage'
    
    elif data == "set_stoploss":
        await query.edit_message_text("<b>🛑 Set Stop Loss</b>\n\nSend the stop loss percentage (e.g., 20 for 20%):", parse_mode=ParseMode.HTML); context.user_data['setting'] = 'stoploss'
    
    elif data == "set_takeprofit":
        await query.edit_message_text("<b>🎯 Set Take Profit</b>\n\nSend the multiplier (e.g., 3 for 3x):", parse_mode=ParseMode.HTML); context.user_data['setting'] = 'takeprofit'

# ═══════════════════════════════════════════════════════════
# MESSAGE HANDLER
# ═══════════════════════════════════════════════════════════
async def message_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    text = update.message.text.strip()
    if 'setting' in context.user_data:
        setting = context.user_data['setting']
        try:
            value = float(text); user_id = update.effective_user.id
            conn = sqlite3.connect(DATABASE_PATH); c = conn.cursor()
            if setting == 'slippage': c.execute("INSERT OR REPLACE INTO user_settings (user_id, default_slippage) VALUES (?, ?)", (user_id, value)); await update.message.reply_text(f"✅ Slippage set to {value}%", reply_markup=get_main_menu_keyboard())
            elif setting == 'stoploss': c.execute("INSERT OR REPLACE INTO user_settings (user_id, stop_loss_pct) VALUES (?, ?)", (user_id, value)); await update.message.reply_text(f"✅ Stop Loss set to {value}%", reply_markup=get_main_menu_keyboard())
            elif setting == 'takeprofit': c.execute("INSERT OR REPLACE INTO user_settings (user_id, take_profit_mult) VALUES (?, ?)", (user_id, value)); await update.message.reply_text(f"✅ Take Profit set to {value}x", reply_markup=get_main_menu_keyboard())
            conn.commit(); conn.close(); del context.user_data['setting']; return
        except ValueError: await update.message.reply_text("❌ Invalid number. Try again."); return
    if len(text) >= 32 and len(text) <= 44: context.args = [text]; await load_token_command(update, context)

# ═══════════════════════════════════════════════════════════
# MAIN
# ═══════════════════════════════════════════════════════════
def main():
    init_db()
    if not TELEGRAM_BOT_TOKEN or TELEGRAM_BOT_TOKEN == "YOUR_BOT_TOKEN_HERE": logger.error("❌ TELEGRAM_BOT_TOKEN not set!"); return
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
    application.add_handler(CommandHandler("track", tracker_start_command))
    application.add_handler(CommandHandler("tracked", tracker_list_command))
    application.add_handler(CommandHandler("untrack", tracker_stop_command))
    application.add_handler(CallbackQueryHandler(callback_handler))
    application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, message_handler))
    
    asyncio.get_event_loop().create_task(mm_tracker.start_tracking(application))
    asyncio.get_event_loop().create_task(deploy_scanner.start(application))
    
    logger.info("🐂 APEX DESK + Live Deploy Scanner starting on MAINNET...")
    application.run_polling(allowed_updates=Update.ALL_TYPES)

if __name__ == "__main__":
    main()
