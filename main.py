import logging
from telegram.ext import Application, CommandHandler, MessageHandler, CallbackQueryHandler, filters
from config import settings
from database import Database
from handlers import (
    start, callback, upload_file, alive, wantcheck, help_cmd, stats, users,
    broadcast, settings_cmd, setchannel, addpremium, removepremium, premium,
    genlink, batch, universal_link, special_link, shortener, store, store_channel,
    listfiles, deletefile, cancel, done
)

logging.basicConfig(
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
    level=getattr(logging, settings.LOG_LEVEL.upper(), logging.INFO)
)
log = logging.getLogger("ro_file_bot")

def main():
    db = Database(settings.MONGODB_URI, settings.DB_NAME)

    async def on_startup(application):
        db.connect()

    async def on_shutdown(application):
        db.close()

    app = Application.builder().token(settings.BOT_TOKEN).post_init(on_startup).post_shutdown(on_shutdown).build()
    app.bot_data["db"] = db
    app.bot_data["settings"] = settings

    commands = {
        "start": start, "alive": alive, "wantCheck": wantcheck, "help": help_cmd,
        "stats": stats, "users": users, "broadcast": broadcast, "settings": settings_cmd,
        "setchannel": setchannel, "addpremium": addpremium, "remove_premium": removepremium,
        "premium": premium, "genlink": genlink, "batch": batch, "done": done,
        "universal_link": universal_link, "special_link": special_link,
        "shortener": shortener, "store": store, "store_channel": store_channel,
        "files": listfiles, "deletefile": deletefile, "cancel": cancel,
    }
    for name, fn in commands.items():
        app.add_handler(CommandHandler(name, fn))
    app.add_handler(CallbackQueryHandler(callback))
    app.add_handler(MessageHandler(filters.ChatType.PRIVATE & (filters.Document.ALL | filters.VIDEO | filters.AUDIO | filters.PHOTO | filters.ANIMATION | filters.VOICE), upload_file))
    app.add_handler(MessageHandler(filters.ChatType.PRIVATE & filters.TEXT & ~filters.COMMAND, upload_file))
    log.info("RO File Bot is starting")
    app.run_polling(allowed_updates=["message", "callback_query"])

if __name__ == "__main__":
    main()
