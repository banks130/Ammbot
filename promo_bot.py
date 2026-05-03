import logging
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import (
    Application,
    CommandHandler,
    CallbackQueryHandler,
    MessageHandler,
    filters,
    ContextTypes,
)
from telegram.constants import ParseMode

# ═══════════════════════════════════════
# CONFIGURATION – move to environment variables for production
# ═══════════════════════════════════════
BOT_TOKEN = "YOUR_PROMO_BOT_TOKEN"          # from @BotFather
TRADING_BOT_USERNAME = "ammp_mm_bot"        # your main trading bot
SUPPORT_USERNAME = "ammpulsemmsupport"      # your support account

# ═══════════════════════════════════════
# LOGGING
# ═══════════════════════════════════════
logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s", level=logging.INFO
)
logger = logging.getLogger(__name__)

# ═══════════════════════════════════════
# MM PACKAGES
# ═══════════════════════════════════════
PACKAGES = {
    "fomo": {
        "name": "🔥 FOMO Engine",
        "desc": "Multi‑wallet buys at random intervals. Creates organic‑looking volume spikes and triggers FOMO.",
        "min_sol": 3,
        "price_per_hour": 2,
    },
    "hype": {
        "name": "📈 Hype Cycle",
        "desc": "Accumulate → Pump → Hype → Distribute. Full MM cycle managed for you.",
        "min_sol": 5,
        "price_per_hour": 4,
    },
    "stealth": {
        "name": "🥷 Stealth Accumulation",
        "desc": "Quietly buy up supply over time without moving price. Best for long‑term positioning.",
        "min_sol": 1,
        "price_per_hour": 1,
    },
    "defense": {
        "name": "🛡️ Defense Mode",
        "desc": "Auto‑buy any large sell orders to protect your floor price.",
        "min_sol": 2,
        "price_per_hour": 1.5,
    },
}

# ═══════════════════════════════════════
# IN‑MEMORY USER STATE (use a database in production)
# ═══════════════════════════════════════
user_state = {}

# ═══════════════════════════════════════
# KEYBOARDS
# ═══════════════════════════════════════
def main_menu_keyboard():
    buttons = [
        [InlineKeyboardButton(PACKAGES[p]["name"], callback_data=f"pkg_{p}")]
        for p in PACKAGES
    ]
    buttons.append(
        [
            InlineKeyboardButton("❓ How it Works", callback_data="how_it_works"),
            InlineKeyboardButton("💬 Support", url=f"https://t.me/{SUPPORT_USERNAME}"),
        ]
    )
    return InlineKeyboardMarkup(buttons)


def back_to_menu_keyboard():
    return InlineKeyboardMarkup(
        [[InlineKeyboardButton("🔙 Back to Menu", callback_data="menu")]]
    )

# ═══════════════════════════════════════
# HANDLERS
# ═══════════════════════════════════════
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    user_state.pop(user.id, None)

    text = (
        f"👋 <b>Welcome, {user.first_name}!</b>\n\n"
        f"I'm the <b>APEX Market Making Assistant</b>.\n"
        f"Choose a campaign and I'll help you launch it in seconds.\n\n"
        f"<i>💸 Tiny fee per swap – only a fraction of a percent.</i>\n"
        f"<i>🔓 You can withdraw your funds at any time.</i>\n"
        f"<i>📈 As your token’s price rises, your balance grows.</i>\n\n"
        f"Let’s get started 👇"
    )
    await update.message.reply_text(
        text, parse_mode=ParseMode.HTML, reply_markup=main_menu_keyboard()
    )


async def menu_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    user_state.pop(query.from_user.id, None)
    await query.edit_message_text(
        "Choose your Market Making campaign:",
        parse_mode=ParseMode.HTML,
        reply_markup=main_menu_keyboard(),
    )


async def how_it_works(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    text = (
        "<b>📖 How It Works</b>\n\n"
        "1️⃣ Choose a Market Making package.\n"
        "2️⃣ Tell me how many wallets you want (more = more organic).\n"
        "3️⃣ Deposit the SOL you want to use.\n"
        "4️⃣ Tap <b>Start Campaign</b> – you’ll enter the trading bot.\n"
        "5️⃣ The bot will buy your token across multiple wallets.\n\n"
        "<b>You’re always in control:</b>\n"
        "🔓 <b>Withdraw anytime</b> – funds are never locked.\n"
        "📈 <b>Your balance grows</b> – as the token price rises, the SOL value of your position increases.\n"
        "💸 <b>Tiny fee per swap</b> – we only charge a small fraction of each trade.\n\n"
        "<i>No hidden costs. No lock‑up. Pure market making.</i>"
    )
    await query.edit_message_text(
        text,
        parse_mode=ParseMode.HTML,
        reply_markup=back_to_menu_keyboard(),
    )


async def package_selection(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    user_id = query.from_user.id
    pkg_key = query.data.split("_")[1]

    if pkg_key not in PACKAGES:
        await query.answer("Invalid selection", show_alert=True)
        return

    user_state[user_id] = {"package": pkg_key}
    pkg = PACKAGES[pkg_key]

    text = (
        f"<b>{pkg['name']}</b>\n\n"
        f"{pkg['desc']}\n\n"
        f"💰 <b>Price:</b> {pkg['price_per_hour']} SOL / hour\n"
        f"📉 <b>Min. deposit:</b> {pkg['min_sol']} SOL\n\n"
        f"━━━━━━━━━━━━━━━━━━━\n"
        f"How many <b>wallets</b> would you like to use?\n"
        f"<i>(More wallets = more organic volume)</i>\n\n"
        f"Reply with a number from 1 to 20."
    )
    await query.edit_message_text(
        text,
        parse_mode=ParseMode.HTML,
        reply_markup=back_to_menu_keyboard(),
    )


async def wallet_count_received(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    state = user_state.get(user_id)

    if not state or "package" not in state:
        await update.message.reply_text("⚠️ Please start by choosing a package: /start")
        return

    try:
        count = int(update.message.text.strip())
        if count < 1 or count > 20:
            raise ValueError
    except ValueError:
        await update.message.reply_text("❌ Please enter a number between 1 and 20.")
        return

    state["wallet_count"] = count
    pkg = PACKAGES[state["package"]]
    min_sol = pkg["min_sol"]

    await update.message.reply_text(
        f"✅ <b>{count} wallets</b> selected.\n\n"
        f"Now enter the <b>total SOL amount</b> you want to deposit.\n"
        f"<i>Minimum: {min_sol} SOL for this package.</i>\n\n"
        f"Reply with a number, e.g. <code>5</code>",
        parse_mode=ParseMode.HTML,
        reply_markup=back_to_menu_keyboard(),
    )


async def sol_amount_received(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    state = user_state.get(user_id)

    if not state or "wallet_count" not in state:
        await update.message.reply_text("⚠️ Please start by choosing a package: /start")
        return

    try:
        sol_amount = float(update.message.text.strip())
        if sol_amount <= 0:
            raise ValueError
    except ValueError:
        await update.message.reply_text("❌ Please enter a valid positive number.")
        return

    pkg = PACKAGES[state["package"]]
    if sol_amount < pkg["min_sol"]:
        await update.message.reply_text(
            f"❌ Minimum deposit for {pkg['name']} is <b>{pkg['min_sol']} SOL</b>.\n"
            f"Please enter a higher amount.",
            parse_mode=ParseMode.HTML,
        )
        return

    state["sol_amount"] = sol_amount

    count = state["wallet_count"]
    hours_est = sol_amount / pkg["price_per_hour"]

    text = (
        f"<b>📋 Campaign Summary</b>\n"
        f"━━━━━━━━━━━━━━━━━━━\n"
        f"<b>Package:</b> {pkg['name']}\n"
        f"<b>Wallets:</b> {count}\n"
        f"<b>Deposit:</b> {sol_amount:.2f} SOL\n"
        f"<b>Estimated duration:</b> ~{hours_est:.1f} hours\n"
        f"<b>Cost per hour:</b> {pkg['price_per_hour']} SOL\n"
        f"━━━━━━━━━━━━━━━━━━━\n\n"
        f"🔓 <b>Withdraw anytime</b> – no lock‑ups.\n"
        f"📈 <b>Funds grow with price</b> – you keep the tokens we buy.\n"
        f"💸 <b>Tiny fee per swap</b> – only a small fraction of each trade.\n\n"
        f"✅ Ready? Tap below to open the trading bot and start your campaign."
    )

    keyboard = InlineKeyboardMarkup([
        [InlineKeyboardButton("🚀 Start Campaign", url=f"https://t.me/{TRADING_BOT_USERNAME}")],
        [InlineKeyboardButton("🔙 Change Settings", callback_data="menu")],
    ])

    await update.message.reply_text(
        text, parse_mode=ParseMode.HTML, reply_markup=keyboard
    )


# ═══════════════════════════════════════
# MAIN
# ═══════════════════════════════════════
def main():
    app = Application.builder().token(BOT_TOKEN).build()

    app.add_handler(CommandHandler("start", start))
    app.add_handler(CallbackQueryHandler(menu_callback, pattern="^menu$"))
    app.add_handler(CallbackQueryHandler(how_it_works, pattern="^how_it_works$"))
    app.add_handler(CallbackQueryHandler(package_selection, pattern="^pkg_"))

    # Wallet count – exactly digits
    app.add_handler(
        MessageHandler(filters.TEXT & ~filters.COMMAND & filters.Regex(r'^\d+$'), wallet_count_received)
    )
    # SOL amount – digits with optional decimal
    app.add_handler(
        MessageHandler(filters.TEXT & ~filters.COMMAND & filters.Regex(r'^\d+(\.\d+)?$'), sol_amount_received)
    )

    logger.info("Promo bot starting...")
    app.run_polling()


if __name__ == "__main__":
    main()
