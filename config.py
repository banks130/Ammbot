import os
from dotenv import load_dotenv

# Load .env file
load_dotenv()

# ═══════════════════════════════════════════════════════════
# TELEGRAM CONFIGURATION
# ═══════════════════════════════════════════════════════════
TELEGRAM_BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")
if not TELEGRAM_BOT_TOKEN:
    raise ValueError("❌ TELEGRAM_BOT_TOKEN not set in .env file or Railway Variables")

ADMIN_IDS_RAW = os.getenv("ADMIN_IDS", "")
ADMIN_IDS = [int(id.strip()) for id in ADMIN_IDS_RAW.split(",") if id.strip()] if ADMIN_IDS_RAW else []

# ═══════════════════════════════════════════════════════════
# SOLANA RPC (MAINNET ONLY)
# ═══════════════════════════════════════════════════════════
SOLANA_RPC_URL = os.getenv("SOLANA_RPC_URL", "https://api.mainnet-beta.solana.com")
SOLANA_WS_URL = os.getenv("SOLANA_WS_URL", SOLANA_RPC_URL.replace("https", "wss").replace("http", "ws"))

# ═══════════════════════════════════════════════════════════
# API ENDPOINTS
# ═══════════════════════════════════════════════════════════
JUPITER_QUOTE_API = os.getenv("JUPITER_QUOTE_API", "https://quote-api.jup.ag/v6")
JUPITER_SWAP_API = os.getenv("JUPITER_SWAP_API", "https://quote-api.jup.ag/v6/swap")
JUPITER_PRICE_API = os.getenv("JUPITER_PRICE_API", "https://price.jup.ag/v6")
DEXSCREENER_API = os.getenv("DEXSCREENER_API", "https://api.dexscreener.com/latest/dex/tokens")

BIRDEYE_API_KEY = os.getenv("BIRDEYE_API_KEY", "")
BIRDEYE_API = os.getenv("BIRDEYE_API", "https://public-api.birdeye.so")

# ═══════════════════════════════════════════════════════════
# DATABASE
# ═══════════════════════════════════════════════════════════
DATABASE_PATH = os.getenv("DATABASE_PATH", "apex_bot.db")
DATABASE_URL = os.getenv("DATABASE_URL", "")

# ═══════════════════════════════════════════════════════════
# TRADING PARAMETERS
# ═══════════════════════════════════════════════════════════
DEFAULT_SLIPPAGE = float(os.getenv("DEFAULT_SLIPPAGE", "1.0"))
DEFAULT_GAS_FEE = float(os.getenv("DEFAULT_GAS_FEE", "0.000005"))
DEFAULT_STOP_LOSS = float(os.getenv("DEFAULT_STOP_LOSS", "25"))
DEFAULT_TAKE_PROFIT = float(os.getenv("DEFAULT_TAKE_PROFIT", "5.0"))
MAX_TRADE_AMOUNT = float(os.getenv("MAX_TRADE_AMOUNT", "100"))
MIN_TRADE_AMOUNT = float(os.getenv("MIN_TRADE_AMOUNT", "0.01"))

# ═══════════════════════════════════════════════════════════
# MM STRATEGY
# ═══════════════════════════════════════════════════════════
ACCUM_BUY_AMOUNT = float(os.getenv("ACCUM_BUY_AMOUNT", "0.5"))
PUMP_BUY_AMOUNT = float(os.getenv("PUMP_BUY_AMOUNT", "1.0"))
DIST_SELL_PERCENT = int(os.getenv("DIST_SELL_PERCENT", "25"))

# ═══════════════════════════════════════════════════════════
# SECURITY
# ═══════════════════════════════════════════════════════════
ENCRYPTION_KEY = os.getenv("ENCRYPTION_KEY", "")
if not ENCRYPTION_KEY:
    print("⚠️ WARNING: ENCRYPTION_KEY not set. Wallet private keys will not be encrypted.")

# ═══════════════════════════════════════════════════════════
# LOGGING
# ═══════════════════════════════════════════════════════════
LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO")
LOG_FILE = os.getenv("LOG_FILE", "apex_bot.log")

# ═══════════════════════════════════════════════════════════
# NOTIFICATIONS
# ═══════════════════════════════════════════════════════════
SEND_TRADE_NOTIFICATIONS = os.getenv("SEND_TRADE_NOTIFICATIONS", "true").lower() == "true"
SEND_ERROR_NOTIFICATIONS = os.getenv("SEND_ERROR_NOTIFICATIONS", "true").lower() == "true"

# ═══════════════════════════════════════════════════════════
# AUTO-SELL
# ═══════════════════════════════════════════════════════════
AUTO_SELL_ENABLED = os.getenv("AUTO_SELL_ENABLED", "false").lower() == "true"
POSITION_CHECK_INTERVAL = int(os.getenv("POSITION_CHECK_INTERVAL", "30"))

# ═══════════════════════════════════════════════════════════
# RATE LIMITS
# ═══════════════════════════════════════════════════════════
DEXSCREENER_RATE_LIMIT = int(os.getenv("DEXSCREENER_RATE_LIMIT", "60"))
JUPITER_RATE_LIMIT = int(os.getenv("JUPITER_RATE_LIMIT", "60"))
RPC_RATE_LIMIT = int(os.getenv("RPC_RATE_LIMIT", "50"))

# ═══════════════════════════════════════════════════════════
# ENVIRONMENT
# ═══════════════════════════════════════════════════════════
NETWORK = os.getenv("NETWORK", "mainnet")
if NETWORK != "mainnet":
    raise ValueError("❌ NETWORK must be 'mainnet' — testnet is not supported")

BOT_MODE = os.getenv("BOT_MODE", "polling")
WEBHOOK_URL = os.getenv("WEBHOOK_URL", "")
WEBHOOK_PORT = int(os.getenv("WEBHOOK_PORT", "8443"))
WEBHOOK_LISTEN = os.getenv("WEBHOOK_LISTEN", "0.0.0.0")

# ═══════════════════════════════════════════════════════════
# FEATURE FLAGS
# ═══════════════════════════════════════════════════════════
ENABLE_CHARTS = os.getenv("ENABLE_CHARTS", "true").lower() == "true"
ENABLE_COORDINATED_BUYS = os.getenv("ENABLE_COORDINATED_BUYS", "false").lower() == "true"
ENABLE_WALLET_CREATION = os.getenv("ENABLE_WALLET_CREATION", "true").lower() == "true"
ENABLE_WALLET_IMPORT = os.getenv("ENABLE_WALLET_IMPORT", "true").lower() == "true"
ENABLE_TOKEN_ANALYSIS = os.getenv("ENABLE_TOKEN_ANALYSIS", "true").lower() == "true"

# ═══════════════════════════════════════════════════════════
# MM TRACKER CONFIGURATION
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
if not TELEGRAM_BOT_TOKEN:
    raise ValueError("❌ TELEGRAM_BOT_TOKEN is required!")

if ADMIN_IDS:
    print(f"✅ Admin notifications enabled for IDs: {ADMIN_IDS}")
else:
    print("⚠️ No ADMIN_IDS configured — admin notifications disabled")

if TRACKER_CHANNEL_ID:
    print(f"✅ MM Tracker alerts will post to: {TRACKER_CHANNEL_ID}")
else:
    print("⚠️ No TRACKER_CHANNEL_ID set — tracker alerts disabled")

print(f"🔍 Tracker config: check every {TRACKER_CHECK_INTERVAL}s, min liq ${TRACKER_MIN_LIQUIDITY}, min vol ${TRACKER_MIN_VOLUME}")
print(f"📊 Tracking multipliers: {TRACKER_MULTIPLIERS}")
print(f"🌐 Network: {NETWORK}")
print(f"📡 RPC: {SOLANA_RPC_URL[:50]}...")
