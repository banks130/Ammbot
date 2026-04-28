import os
from dotenv import load_dotenv

load_dotenv()

TELEGRAM_BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")
SOLANA_RPC_URL = os.getenv("SOLANA_RPC_URL", "https://api.mainnet-beta.solana.com")
JUPITER_QUOTE_API = os.getenv("JUPITER_QUOTE_API", "https://quote-api.jup.ag/v6")
JUPITER_SWAP_API = os.getenv("JUPITER_SWAP_API", "https://quote-api.jup.ag/v6/swap")
DEXSCREENER_API = os.getenv("DEXSCREENER_API", "https://api.dexscreener.com/latest/dex/tokens")
DATABASE_PATH = os.getenv("DATABASE_PATH", "apex_bot.db")
DEFAULT_SLIPPAGE = float(os.getenv("DEFAULT_SLIPPAGE", "1.0"))
LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO")
