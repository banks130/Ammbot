import os
from dotenv import load_dotenv
load_dotenv()

TELEGRAM_BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")
if not TELEGRAM_BOT_TOKEN: raise ValueError("❌ TELEGRAM_BOT_TOKEN not set")

ADMIN_IDS_RAW = os.getenv("ADMIN_IDS", "")
ADMIN_IDS = [int(id.strip()) for id in ADMIN_IDS_RAW.split(",") if id.strip()] if ADMIN_IDS_RAW else []

SOLANA_RPC_URL = os.getenv("SOLANA_RPC_URL", "https://api.mainnet-beta.solana.com")
JUPITER_QUOTE_API = os.getenv("JUPITER_QUOTE_API", "https://quote-api.jup.ag/v6")
JUPITER_SWAP_API = os.getenv("JUPITER_SWAP_API", "https://quote-api.jup.ag/v6/swap")
DEXSCREENER_API = os.getenv("DEXSCREENER_API", "https://api.dexscreener.com/latest/dex/tokens")
DATABASE_PATH = os.getenv("DATABASE_PATH", "apex_bot.db")

DEFAULT_SLIPPAGE = float(os.getenv("DEFAULT_SLIPPAGE", "1.0"))
DEFAULT_STOP_LOSS = float(os.getenv("DEFAULT_STOP_LOSS", "25"))
DEFAULT_TAKE_PROFIT = float(os.getenv("DEFAULT_TAKE_PROFIT", "5.0"))
DEFAULT_GAS_FEE = float(os.getenv("DEFAULT_GAS_FEE", "0.000005"))

LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO")

TRACKER_CHANNEL_ID = os.getenv("TRACKER_CHANNEL_ID", "")
TRACKER_CHECK_INTERVAL = int(os.getenv("TRACKER_CHECK_INTERVAL", "30"))
TRACKER_MIN_LIQUIDITY = float(os.getenv("TRACKER_MIN_LIQUIDITY", "500"))
TRACKER_MIN_VOLUME = float(os.getenv("TRACKER_MIN_VOLUME", "1000"))
TRACKER_MULTIPLIERS_RAW = os.getenv("TRACKER_MULTIPLIERS", "2,4,8,16,32,64,128")
TRACKER_MULTIPLIERS = [float(x.strip()) for x in TRACKER_MULTIPLIERS_RAW.split(",") if x.strip()]

DEPLOY_SCAN_INTERVAL = int(os.getenv("DEPLOY_SCAN_INTERVAL", "15"))
DEPLOY_MIN_LIQUIDITY = float(os.getenv("DEPLOY_MIN_LIQUIDITY", "100"))
DEPLOY_MULTIPLIERS_RAW = os.getenv("DEPLOY_MULTIPLIERS", "2,3,5,10,25,50,100")
DEPLOY_MULTIPLIERS = [float(x.strip()) for x in DEPLOY_MULTIPLIERS_RAW.split(",") if x.strip()]

if ADMIN_IDS: print(f"✅ Admin IDs: {ADMIN_IDS}")
if TRACKER_CHANNEL_ID: print(f"✅ Tracker channel: {TRACKER_CHANNEL_ID}")
else: print("⚠️ No TRACKER_CHANNEL_ID set")
print(f"🔍 Tracker: every {TRACKER_CHECK_INTERVAL}s | Deploy scanner: every {DEPLOY_SCAN_INTERVAL}s")
print(f"🌐 Network: mainnet")
