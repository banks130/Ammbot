import asyncio
import json
import logging
import sqlite3
import time
import re
from datetime import datetime, timedelta
from typing import Optional, List

import aiohttp
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import Application, CommandHandler, MessageHandler, filters, ContextTypes
from telegram.constants import ParseMode

from config import *

# ═══════════════════════════════════════
# LOGGING
# ═══════════════════════════════════════
logging.basicConfig(format='%(asctime)s - %(levelname)s - %(message)s', level=logging.INFO)
logger = logging.getLogger(__name__)

# ═══════════════════════════════════════
# CONSTANTS
# ═══════════════════════════════════════
BOT_USERNAME = "ammp_mm_bot"                # Your trading bot
SOLANA_ADDRESS_RE = re.compile(r'([1-9A-HJ-NP-Za-km-z]{32,44})')

# ═══════════════════════════════════════
# DATABASE
# ═══════════════════════════════════════
def init_db():
    conn = sqlite3.connect(DATABASE_PATH)
    c = conn.cursor()
    c.execute('''CREATE TABLE IF NOT EXISTS tracked_tokens (
        token_address TEXT PRIMARY KEY, symbol TEXT, entry_price REAL,
        current_price REAL, highest_price REAL, liquidity REAL,
        volume_24h REAL, last_multiplier REAL DEFAULT 1.0,
        alerts_sent TEXT DEFAULT '[]', added_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        pair_address TEXT, dex TEXT, is_active INTEGER DEFAULT 1
    )''')
    conn.commit()
    conn.close()

# ═══════════════════════════════════════
# UTILITIES
# ═══════════════════════════════════════
def format_usd(value: float) -> str:
    if value >= 1e9: return f"${value/1e9:.2f}B"
    elif value >= 1e6: return f"${value/1e6:.2f}M"
    elif value >= 1e3: return f"${value/1e3:.1f}K"
    elif value >= 1: return f"${value:.2f}"
    elif value >= 0.01: return f"${value:.4f}"
    elif value >= 0.0001: return f"${value:.6f}"
    else: return f"${value:.8f}"

def short_address(address: str) -> str:
    if len(address) <= 12: return address
    return f"{address[:4]}...{address[-4:]}"

# ═══════════════════════════════════════
# TOKEN DATA FETCHER (DexScreener)
# ═══════════════════════════════════════
class TokenDataFetcher:
    async def get_token_info(self, token_address: str) -> Optional[dict]:
        try:
            async with aiohttp.ClientSession() as session:
                async with session.get(f"{DEXSCREENER_API}/{token_address}") as resp:
                    data = await resp.json()
                    pairs = [p for p in data.get('pairs', [])
                             if p.get('chainId') == 'solana' and p.get('liquidity', {}).get('usd', 0) > 0]
                    if not pairs: return None
                    pair = max(pairs, key=lambda x: x.get('liquidity', {}).get('usd', 0))
                    return {
                        "symbol": pair.get('baseToken', {}).get('symbol', '???'),
                        "name": pair.get('baseToken', {}).get('name', '???'),
                        "price": float(pair.get('priceUsd', 0)),
                        "mcap": pair.get('fdv', 0) or pair.get('marketCap', 0),
                        "liquidity": pair.get('liquidity', {}).get('usd', 0),
                        "volume_24h": pair.get('volume', {}).get('h24', 0),
                        "price_change_24h": pair.get('priceChange', {}).get('h24', 0),
                        "pair_address": pair.get('pairAddress', ''),
                        "dex": pair.get('dexId', 'unknown'),
                        "buys_24h": int(pair.get('txns', {}).get('h24', {}).get('buys', 0) or 0),
                        "sells_24h": int(pair.get('txns', {}).get('h24', {}).get('sells', 0) or 0),
                        "url": pair.get('url', ''),
                    }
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

# ═══════════════════════════════════════
# CARD GENERATORS
# ═══════════════════════════════════════
def get_monkey(mult):
    if mult >= 128: return "💀"
    elif mult >= 64: return "🤑"
    elif mult >= 32: return "🐵"
    elif mult >= 16: return "🚀"
    elif mult >= 8: return "📈"
    elif mult >= 4: return "💎"
    elif mult >= 2: return "🔥"
    return "👀"

def generate_entry_card(info):
    monkey = "🐵" if info.get('price_change_24h', 0) > 10 else "🙈"
    symbol = info.get('symbol', '???'); name = info.get('name', symbol)
    price = info.get('price', 0); liquidity = info.get('liquidity', 0)
    volume = info.get('volume_24h', 0); mcap = info.get('mcap', 0)
    buys = info.get('buys_24h', 0); sells = info.get('sells_24h', 0)
    pair_addr = info.get('pair_address', ''); dex = info.get('dex', 'unknown').upper()
    address = info.get('address', ''); change = info.get('price_change_24h', 0)
    vol_liq = volume / liquidity if liquidity > 0 else 0
    bs = buys / sells if sells > 0 else 1.0
    tokens_per_sol = 1 / price if price > 0 else 0
    impact = (volume / liquidity * 0.1) if liquidity > 0 else 0
    return (
        f"<b>🐂 MM ACTIVITY DETECTED</b>\n━━━━━━━━━━━━━━━━━━━\n\n"
        f"<b>💰 {symbol} | {name}</b>\n"
        f"<b>📍 CA:</b> <code>{address}</code>\n"
        f"<b>🔗 LP:</b> <code>{short_address(pair_addr)}</code>\n"
        f"<b>🏦 DEX:</b> {dex}\n\n"
        f"<b>💲 Price:</b> ${price:.8f} | <b>24h:</b> {change:+.1f}%\n"
        f"<b>📊 MCap:</b> {format_usd(mcap)}\n"
        f"<b>💧 Liquidity:</b> {format_usd(liquidity)}\n"
        f"<b>📈 Volume 24h:</b> {format_usd(volume)}\n"
        f"<b>📊 Vol/Liq:</b> {vol_liq:.1f}x\n"
        f"<b>🟢 Buys:</b> {buys} | <b>🔴 Sells:</b> {sells}\n"
        f"<b>📊 B/S Ratio:</b> {bs:.2f}\n\n"
        f"<b>⚖️ 1 SOL ⇄ {tokens_per_sol:,.0f} {symbol}</b>\n"
        f"<b>🏷️ Price Impact:</b> {impact:.2f}%\n\n"
        f"<b>🎯 Tracking:</b> {' → '.join([f'{m}x' for m in TRACKER_MULTIPLIERS[:5]])}...\n\n"
        f"━━━━━━━━━━━━━━━━━━━\n<b>{monkey} Watching for 2x...</b>\n\n"
        f"<b>🚀 Trade this on @{BOT_USERNAME}</b>"
    )

def generate_multiplier_card(info, entry_price, multiplier, highest_price):
    monkey = get_monkey(multiplier)
    gain = (multiplier - 1) * 100
    from_ath = ((info['price'] - highest_price) / highest_price * 100) if highest_price > 0 else 0
    symbol = info.get('symbol', '???'); name = info.get('name', symbol)
    price = info.get('price', 0); liquidity = info.get('liquidity', 0)
    volume = info.get('volume_24h', 0); mcap = info.get('mcap', 0)
    buys = info.get('buys_24h', 0); sells = info.get('sells_24h', 0)
    pair_addr = info.get('pair_address', ''); dex = info.get('dex', 'unknown').upper()
    address = info.get('address', ''); change = info.get('price_change_24h', 0)
    vol_liq = volume / liquidity if liquidity > 0 else 0
    tokens_per_sol = 1 / price if price > 0 else 0
    impact = (volume / liquidity * 0.1) if liquidity > 0 else 0
    status = "BLASTING" if multiplier >= 8 else ("PUMPING" if multiplier >= 4 else "CLIMBING")
    return (
        f"<b>{monkey} {int(multiplier)}x MULTIPLIER HIT!</b>\n━━━━━━━━━━━━━━━━━━━\n\n"
        f"<b>💰 {symbol} | {name}</b>\n"
        f"<b>📍 CA:</b> <code>{address}</code>\n"
        f"<b>🔗 LP:</b> <code>{short_address(pair_addr)}</code>\n"
        f"<b>🏦 DEX:</b> {dex}\n\n"
        f"<b>💲 Entry:</b> ${entry_price:.8f}\n"
        f"<b>📊 Current:</b> ${price:.8f} | <b>24h:</b> {change:+.1f}%\n"
        f"<b>📈 Gain:</b> +{gain:.0f}%\n"
        f"<b>🏔️ ATH:</b> ${highest_price:.8f} ({from_ath:+.1f}% from ATH)\n"
        f"<b>📊 MCap:</b> {format_usd(mcap)}\n"
        f"<b>💧 Liquidity:</b> {format_usd(liquidity)}\n"
        f"<b>📈 Volume 24h:</b> {format_usd(volume)}\n"
        f"<b>📊 Vol/Liq:</b> {vol_liq:.1f}x\n"
        f"<b>🟢 Buys:</b> {buys} | <b>🔴 Sells:</b> {sells}\n\n"
        f"<b>⚖️ 1 SOL ⇄ {tokens_per_sol:,.0f} {symbol}</b>\n"
        f"<b>🏷️ Price Impact:</b> {impact:.2f}%\n\n"
        f"━━━━━━━━━━━━━━━━━━━\n<b>{monkey} STATUS: {status}</b>\n"
        f"<i>Next alert at {int(multiplier * 2)}x</i>\n\n"
        f"<b>🚀 Trade this on @{BOT_USERNAME}</b>"
    )

def generate_deploy_card(data, pair, age):
    symbol = data.get('symbol', '???'); name = data.get('name', symbol)
    price = data.get('price', 0); liquidity = data.get('liquidity', 0)
    volume = data.get('volume_24h', 0); buys = data.get('buys_24h', 0)
    sells = data.get('sells_24h', 0); mcap = data.get('mcap', 0)
    dex = data.get('dex', 'unknown').upper(); pair_addr = data.get('pair_address', '')
    address = data.get('address', '')
    vol_liq = volume / liquidity if liquidity > 0 else 0
    bs = buys / sells if sells > 0 else 1.0
    tokens_per_sol = 1 / price if price > 0 else 0
    impact = (volume / liquidity * 0.1) if liquidity > 0 else 0
    return (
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
        f"<b>🏷️ Price Impact:</b> {impact:.2f}%\n\n"
        f"<b>🎯 Tracking:</b> {' → '.join([f'{m}x' for m in DEPLOY_MULTIPLIERS[:5]])}...\n\n"
        f"━━━━━━━━━━━━━━━━━━━\n<b>🐵 MM active within {age}min of deploy!</b>\n\n"
        f"<b>🚀 Trade this on @{BOT_USERNAME}</b>"
    )

def generate_pool_card(data, pair, age):
    symbol = data.get('symbol', '???'); name = data.get('name', symbol)
    liquidity = pair.get('liquidity', {}).get('usd', 0)
    dex = pair.get('dexId', 'unknown').upper(); pair_addr = pair.get('pairAddress', '')
    address = data.get('address', '')
    return (
        f"<b>💧 NEW AMM POOL CREATED</b>\n━━━━━━━━━━━━━━━━━━━\n\n"
        f"<b>💰 {symbol} | {name}</b>\n"
        f"<b>📍 CA:</b> <code>{address}</code>\n"
        f"<b>🔗 LP:</b> <code>{short_address(pair_addr)}</code>\n"
        f"<b>🏦 DEX:</b> {dex}\n"
        f"<b>⏰ Age:</b> {age} min ago\n"
        f"<b>💧 Initial LP:</b> {format_usd(liquidity)}\n\n"
        f"━━━━━━━━━━━━━━━━━━━\n<b>👀 Watching for MM activity...</b>\n\n"
        f"<b>🚀 Trade this on @{BOT_USERNAME}</b>"
    )

def generate_deploy_multiplier_card(t, mult, data):
    monkey = get_monkey(mult)
    symbol = t['symbol']; entry = t['entry_price']
    current = data.get('price', 0); liquidity = data.get('liquidity', 0)
    volume = data.get('volume_24h', 0); mcap = data.get('mcap', 0)
    buys = data.get('buys_24h', 0); sells = data.get('sells_24h', 0)
    address = data.get('address', ''); change = data.get('price_change_24h', 0)
    discovered = datetime.fromisoformat(t['discovered_at']) if t.get('discovered_at') else datetime.utcnow()
    delta = datetime.utcnow() - discovered
    if delta.days > 0: time_text = f"{delta.days}d ago"
    elif delta.seconds >= 3600: time_text = f"{delta.seconds // 3600}h ago"
    elif delta.seconds >= 60: time_text = f"{delta.seconds // 60}m ago"
    else: time_text = f"{delta.seconds}s ago"
    gain = (mult - 1) * 100
    tokens_per_sol = 1 / current if current > 0 else 0
    impact = (volume / liquidity * 0.1) if liquidity > 0 else 0
    return (
        f"<b>{monkey} {int(mult)}x SINCE DEPLOY ({time_text})</b>\n━━━━━━━━━━━━━━━━━━━\n\n"
        f"<b>💰 {symbol}</b>\n"
        f"<b>📍 CA:</b> <code>{address}</code>\n\n"
        f"<b>💲 Entry:</b> ${entry:.8f}\n"
        f"<b>📊 Current:</b> ${current:.8f} | <b>24h:</b> {change:+.1f}%\n"
        f"<b>📈 Gain:</b> +{gain:.0f}%\n"
        f"<b>📊 MCap:</b> {format_usd(mcap)}\n"
        f"<b>💧 Liquidity:</b> {format_usd(liquidity)}\n"
        f"<b>📈 Volume 24h:</b> {format_usd(volume)}\n"
        f"<b>🟢 Buys:</b> {buys} | <b>🔴 Sells:</b> {sells}\n\n"
        f"<b>⚖️ 1 SOL ⇄ {tokens_per_sol:,.0f} {symbol}</b>\n"
        f"<b>🏷️ Price Impact:</b> {impact:.2f}%\n\n"
        f"━━━━━━━━━━━━━━━━━━━\n<b>{monkey} Deploy sniper hit!</b>\n"
        f"<i>Next alert at {int(mult * 2)}x</i>\n\n"
        f"<b>🚀 Trade this on @{BOT_USERNAME}</b>"
    )

# ═══════════════════════════════════════
# CHANNEL POSTING
# ═══════════════════════════════════════
async def post_alert(application, token_address, message):
    if not TRACKER_CHANNEL_ID: return
    try:
        keyboard = InlineKeyboardMarkup([
            [InlineKeyboardButton("🟢 Quick Buy", url=f"https://t.me/{BOT_USERNAME}?start=load_{token_address}")],
        ])
        await application.bot.send_message(
            chat_id=TRACKER_CHANNEL_ID, text=message,
            parse_mode=ParseMode.HTML, reply_markup=keyboard
        )
    except Exception as e: logger.error(f"Alert error: {e}")

# ═══════════════════════════════════════
# MM TRACKER
# ═══════════════════════════════════════
class MMTracker:
    def __init__(self):
        self.tracked_tokens = {}; self.running = False; self._load_from_db()
    def _load_from_db(self):
        try:
            conn = sqlite3.connect(DATABASE_PATH); c = conn.cursor()
            c.execute("SELECT * FROM tracked_tokens WHERE is_active = 1")
            for row in c.fetchall():
                addr, sym, ep, cp, hp, liq, vol, lm, alerts, at, pa, dex, _ = row
                self.tracked_tokens[addr] = {'symbol': sym, 'entry_price': ep, 'current_price': cp,
                    'highest_price': hp, 'liquidity': liq, 'volume': vol, 'last_multiplier': lm,
                    'alerts_sent': json.loads(alerts) if alerts else [1.0], 'added_at': at,
                    'pair_address': pa, 'dex': dex}
            conn.close()
        except Exception as e: logger.error(f"DB load error: {e}")
    def _save_to_db(self, addr):
        try:
            t = self.tracked_tokens.get(addr)
            if not t: return
            conn = sqlite3.connect(DATABASE_PATH); c = conn.cursor()
            c.execute("INSERT OR REPLACE INTO tracked_tokens VALUES (?,?,?,?,?,?,?,?,?,?,?,?,1)",
                      (addr, t['symbol'], t['entry_price'], t['current_price'], t['highest_price'],
                       t['liquidity'], t['volume'], t['last_multiplier'], json.dumps(t['alerts_sent']),
                       t.get('added_at', datetime.utcnow().isoformat()), t['pair_address'], t['dex']))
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
        self.tracked_tokens[addr] = {'symbol': info['symbol'], 'entry_price': info['price'],
            'current_price': info['price'], 'highest_price': info['price'],
            'liquidity': info['liquidity'], 'volume': info['volume_24h'],
            'last_multiplier': 1.0, 'alerts_sent': [1.0],
            'added_at': datetime.utcnow().isoformat(),
            'pair_address': info.get('pair_address', ''), 'dex': info.get('dex', 'unknown')}
        self._save_to_db(addr)
        logger.info(f"Tracking: ${info['symbol']}")
        await post_alert(application, addr, generate_entry_card(info))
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
                await post_alert(application, addr, generate_multiplier_card(info, ep, mult, t['highest_price']))
                break

# ═══════════════════════════════════════
# LIVE DEPLOY SCANNER
# ═══════════════════════════════════════
class LiveDeployScanner:
    def __init__(self):
        self.scanned_addresses = set(); self.tracked = {}; self.running = False
    async def start(self, application: Application):
        if self.running: return
        self.running = True; logger.info("Deploy Scanner started")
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
                        if self.is_fresh_mm_token(token_data, pair):
                            await self.on_new_mm_token(application, token_address, token_data, pair)
                        if self.is_new_amm_pool(pair):
                            await self.on_new_amm_pool(application, token_address, token_data, pair)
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
        self.tracked[address] = {'symbol': symbol, 'entry_price': price, 'current_price': price,
                                 'highest_price': price, 'liquidity': liquidity, 'volume': volume,
                                 'alerts_sent': [1.0], 'discovered_at': datetime.utcnow().isoformat()}
        await post_alert(application, address, generate_deploy_card(data, pair, age))
        if address not in mm_tracker.tracked_tokens:
            await mm_tracker.add_token(application, address, data)
    async def on_new_amm_pool(self, application, address, data, pair):
        symbol = data.get('symbol', '???'); liquidity = pair.get('liquidity', {}).get('usd', 0)
        created_at = pair.get('pairCreatedAt', 0)
        age = int((time.time() * 1000 - created_at) / 60000) if created_at else 0
        if liquidity < 500: return
        await post_alert(application, address, generate_pool_card(data, pair, age))
    async def check_tracked_tokens(self, application):
        for address in list(self.tracked.keys()):
            try:
                token_data = await token_fetcher.get_token_info(address)
                if not token_data: continue
                token_data['address'] = address
                t = self.tracked[address]
                t['current_price'] = token_data.get('price', 0)
                if token_data.get('price', 0) > t['highest_price']:
                    t['highest_price'] = token_data['price']
                entry = t['entry_price']
                if entry > 0:
                    mult = token_data['price'] / entry
                    for target_mult in DEPLOY_MULTIPLIERS:
                        if mult >= target_mult and target_mult not in t['alerts_sent']:
                            t['alerts_sent'].append(target_mult)
                            await post_alert(application, address,
                                generate_deploy_multiplier_card(t, target_mult, token_data))
                            break
            except: pass

# ═══════════════════════════════════════
# PROMOTION WATCHER (auto‑reply)
# ═══════════════════════════════════════
async def promo_watcher(update: Update, context: ContextTypes.DEFAULT_TYPE):
    text = update.message.text or ''
    addresses = SOLANA_ADDRESS_RE.findall(text)
    if not addresses:
        return

    token_address = addresses[0]  # first address found

    message = (
        f"🚀 <b>Want your token to move?</b>\n\n"
        f"Use <b>@ammp_mm_bot</b> for professional Market Making.\n"
        f"Instant buys, volume generation, and real price action.\n\n"
        f"👉 <b>Start now:</b> @ammp_mm_bot"
    )

    keyboard = InlineKeyboardMarkup([
        [InlineKeyboardButton("🟢 Start MM Bot", url="https://t.me/ammp_mm_bot")],
        [InlineKeyboardButton("📊 Analyze this token", url=f"https://t.me/ammp_mm_bot?start=load_{token_address}")]
    ])

    await update.message.reply_text(
        message,
        parse_mode=ParseMode.HTML,
        reply_markup=keyboard,
        disable_web_page_preview=True
    )

# ═══════════════════════════════════════
# START COMMAND
# ═══════════════════════════════════════
async def start_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        f"🐂 <b>APEX DESK — MM Signal Tracker</b>\n\n"
        f"I automatically scan Solana for MM activity and new deploys, "
        f"and post signals to the tracking channel.\n\n"
        f"<b>To trade, use the @{BOT_USERNAME} bot.</b>\n\n"
        f"🔗 Quick Buy buttons in the channel will take you directly to a trade.",
        parse_mode=ParseMode.HTML
    )

# ═══════════════════════════════════════
# MAIN
# ═══════════════════════════════════════
def main():
    init_db()
    if not TELEGRAM_BOT_TOKEN or TELEGRAM_BOT_TOKEN == "YOUR_BOT_TOKEN_HERE":
        logger.error("❌ TELEGRAM_BOT_TOKEN not set!"); return
    application = Application.builder().token(TELEGRAM_BOT_TOKEN).build()

    application.add_handler(CommandHandler("start", start_command))
    # Promotion watcher – catches any text containing a Solana address
    application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, promo_watcher))

    global mm_tracker, deploy_scanner
    mm_tracker = MMTracker()
    deploy_scanner = LiveDeployScanner()
    asyncio.get_event_loop().create_task(mm_tracker.start_tracking(application))
    asyncio.get_event_loop().create_task(deploy_scanner.start(application))

    logger.info("🐂 APEX Signal Tracker + Promotion Watcher starting...")
    application.run_polling()

if __name__ == "__main__":
    main()
