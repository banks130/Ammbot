import os
from dotenv import load_dotenv

load_dotenv()

# ═══════════════════════════════════════════════════════════
# TELEGRAM
# ═══════════════════════════════════════════════════════════
TELEGRAM_BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")
if not TELEGRAM_BOT_TOKEN:
    raise ValueError("❌ TELEGRAM_BOT_TOKEN not set")

ADMIN_IDS_RAW = os.getenv("ADMIN_IDS", "")
ADMIN_IDS = [int(id.strip()) for id in ADMIN_IDS_RAW.split(",") if id.strip()] if ADMIN_IDS_RAW else []

# ═══════════════════════════════════════════════════════════
# SOLANA RPC
# ═══════════════════════════════════════════════════════════
SOLANA_RPC_URL = os.getenv("SOLANA_RPC_URL", "https://api.mainnet-beta.solana.com")

# ═══════════════════════════════════════════════════════════
# API ENDPOINTS
# ═══════════════════════════════════════════════════════════
JUPITER_QUOTE_API = os.getenv("JUPITER_QUOTE_API", "https://quote-api.jup.ag/v6")
JUPITER_SWAP_API = os.getenv("JUPITER_SWAP_API", "https://quote-api.jup.ag/v6/swap")
DEXSCREENER_API = os.getenv("DEXSCREENER_API", "https://api.dexscreener.com/latest/dex/tokens")

# ═══════════════════════════════════════════════════════════
# DATABASE
# ═══════════════════════════════════════════════════════════
DATABASE_PATH = os.getenv("DATABASE_PATH", "apex_bot.db")

# ═══════════════════════════════════════════════════════════
# TRADING
# ═══════════════════════════════════════════════════════════
DEFAULT_SLIPPAGE = float(os.getenv("DEFAULT_SLIPPAGE", "1.0"))
DEFAULT_STOP_LOSS = float(os.getenv("DEFAULT_STOP_LOSS", "25"))
DEFAULT_TAKE_PROFIT = float(os.getenv("DEFAULT_TAKE_PROFIT", "5.0"))
DEFAULT_GAS_FEE = float(os.getenv("DEFAULT_GAS_FEE", "0.000005"))
MAX_TRADE_AMOUNT = float(os.getenv("MAX_TRADE_AMOUNT", "100"))
MIN_TRADE_AMOUNT = float(os.getenv("MIN_TRADE_AMOUNT", "0.01"))

# ═══════════════════════════════════════════════════════════
# LOGGING
# ═══════════════════════════════════════════════════════════
LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO")

# ═══════════════════════════════════════════════════════════
# MM TRACKER
# ═══════════════════════════════════════════════════════════
TRACKER_CHANNEL_ID = os.getenv("TRACKER_CHANNEL_ID", "")
TRACKER_CHECK_INTERVAL = int(os.getenv("TRACKER_CHECK_INTERVAL", "30"))
TRACKER_MIN_LIQUIDITY = float(os.getenv("TRACKER_MIN_LIQUIDITY", "5000"))
TRACKER_MIN_VOLUME = float(os.getenv("TRACKER_MIN_VOLUME", "10000"))
TRACKER_MULTIPLIERS_RAW = os.getenv("TRACKER_MULTIPLIERS", "2,4,8,16,32,64,128")
TRACKER_MULTIPLIERS = [float(x.strip()) for x in TRACKER_MULTIPLIERS_RAW.split(",") if x.strip()]

# ═══════════════════════════════════════════════════════════
# VALIDATION
# ═══════════════════════════════════════════════════════════
if ADMIN_IDS:
    print(f"✅ Admin IDs: {ADMIN_IDS}")
else:
    print("⚠️ No ADMIN_IDS configured")

if TRACKER_CHANNEL_ID:
    print(f"✅ Tracker channel: {TRACKER_CHANNEL_ID}")
else:
    print("⚠️ No TRACKER_CHANNEL_ID set")

print(f"🔍 Tracker: every {TRACKER_CHECK_INTERVAL}s, min liq ${TRACKER_MIN_LIQUIDITY}, multipliers {TRACKER_MULTIPLIERS}")
print(f"🌐 Network: mainnet")
