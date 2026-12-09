import secrets, string, logging, asyncio, re
from datetime import datetime, timezone
from telegram import InlineKeyboardButton, InlineKeyboardMarkup, Update
from telegram.constants import ParseMode
from telegram.ext import ContextTypes
from config import settings

log = logging.getLogger(__name__)
CODE_CHARS = string.ascii_letters + string.digits
MAX_BATCH_FILES = 50

def db(context): return context.bot_data["db"]
def cfg(context): return context.bot_data["settings"]
def is_admin(uid, context): return uid == cfg(context).OWNER_ID
def make_code(n=9): return ''.join(secrets.choice(CODE_CHARS) for _ in range(n))
def home_keyboard():
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("📂 My Files", callback_data="myfiles"),
         InlineKeyboardButton("💎 Premium", callback_data="premium")],
        [InlineKeyboardButton("📊 My Status", callback_data="status"),
         InlineKeyboardButton("ℹ️ Help", callback_data="help")],
        [InlineKeyboardButton("📢 Updates Channel", url=settings.FORCE_JOIN_URL)]
    ])
def premium_keyboard(context):
    return InlineKeyboardMarkup([[InlineKeyboardButton("💎 Get Premium", url=f"https://t.me/{cfg(context).PREMIUM_CONTACT.lstrip('@')}")],
                                 [InlineKeyboardButton("⬅️ Main Menu", callback_data="home")]])
def file_id_from_message(m):
    if m.document: return m.document.file_id, "document", m.document.file_name or "Document"
    if m.video: return m.video.file_id, "video", m.video.file_name or "Video"
    if m.audio: return m.audio.file_id, "audio", m.audio.file_name or "Audio"
    if m.animation: return m.animation.file_id, "animation", "Animation"
    if m.photo: return m.photo[-1].file_id, "photo", "Photo"
    if m.voice: return m.voice.file_id, "voice", "Voice"
    return None, None, None

async def check_join(update, context, uid):
    channel = cfg(context).FORCE_JOIN_CHANNEL
    try:
        member = await context.bot.get_chat_member(channel, uid)
        return member.status in ("member", "administrator", "creator")
    except Exception as e:
        log.warning("Membership check failed: %s", e)
        return False

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    d = db(context); d.touch_user(update.effective_user)
    if context.args:
        payload = context.args[0]
        if payload.startswith("f_"):
            await deliver_file(update, context, payload[2:])
            return
        if payload.startswith("batch_"):
            await deliver_batch(update, context, payload[6:])
            return
        if payload.startswith("m_"):
            await deliver_message(update, context, payload[2:])
            return
    text = (f"✨ <b>WELCOME TO RO FILE BOT</b>\n\n"
            f"Hello, {update.effective_user.mention_html()}!\n"
            "Your organized file delivery assistant.\n\n"
            "📌 Join our updates channel and explore the menu below.")
    await update.message.reply_text(text, parse_mode=ParseMode.HTML, reply_markup=home_keyboard())

async def deliver_file(update, context, code):
    uid = update.effective_user.id
    d = db(context)
    if not await check_join(update, context, uid):
        kb = InlineKeyboardMarkup([
            [InlineKeyboardButton("📢 Join Channel", url=cfg(context).FORCE_JOIN_URL)],
            [InlineKeyboardButton("♻️ I've Joined — Verify", callback_data=f"verify:f_{code}")]
        ])
        await update.message.reply_text("🔒 <b>JOIN REQUIRED</b>\n\nJoin our updates channel first, then tap Verify.", parse_mode=ParseMode.HTML, reply_markup=kb)
        return
    item = d.get_file(code)
    if not item:
        await update.message.reply_text("❌ This file link is invalid or has expired.")
        return
    if not d.can_download(uid, cfg(context).FREE_DAILY_LIMIT):
        used = d.downloads_used(uid)
        await update.message.reply_text(
            f"🚫 <b>DAILY FREE LIMIT REACHED</b>\n\nYou've used {used}/{cfg(context).FREE_DAILY_LIMIT} free downloads today.\n\n💎 Contact {cfg(context).PREMIUM_CONTACT} for Premium access.",
            parse_mode=ParseMode.HTML, reply_markup=premium_keyboard(context))
        return
    try:
        sent = await send_file(context, uid, item)
        d.count_download(uid)
        await schedule_delete(context, uid, sent.message_id, cfg(context).DELETE_AFTER_SECONDS)
        await update.message.reply_text("✅ <b>FILE DELIVERED</b>\n\nThis file message will be deleted in 1 minute. Save it before then.", parse_mode=ParseMode.HTML)
    except Exception:
        log.exception("File delivery failed")
        await update.message.reply_text("⚠️ Couldn't deliver this file right now. Please try again later.")

async def deliver_batch(update, context, code):
    uid = update.effective_user.id
    if not await check_join(update, context, uid):
        kb = InlineKeyboardMarkup([
            [InlineKeyboardButton("📢 Join Channel", url=cfg(context).FORCE_JOIN_URL)],
            [InlineKeyboardButton("♻️ I've Joined — Verify", callback_data=f"verify:batch_{code}")]
        ])
        await update.message.reply_text("🔒 <b>JOIN REQUIRED</b>\n\nJoin our updates channel first, then tap Verify.", parse_mode=ParseMode.HTML, reply_markup=kb)
        return
    await deliver_batch_to_chat(context, uid, code, update.message)

async def deliver_batch_to_chat(context, uid, code, reply_message):
    d = db(context)
    batch_doc = d.get_batch(code)
    if not batch_doc:
        await reply_message.reply_text("❌ This batch link is invalid or has expired.")
        return
    if not d.can_download(uid, cfg(context).FREE_DAILY_LIMIT):
        used = d.downloads_used(uid)
        await reply_message.reply_text(
            f"🚫 <b>DAILY FREE LIMIT REACHED</b>\n\nYou've used {used}/{cfg(context).FREE_DAILY_LIMIT} free downloads today.\n\n💎 Contact {cfg(context).PREMIUM_CONTACT} for Premium access.",
            parse_mode=ParseMode.HTML, reply_markup=premium_keyboard(context))
        return
    delivered = 0
    try:
        for item in batch_doc.get("items", []):
            sent = await send_file(context, uid, item)
            delivered += 1
            await schedule_delete(context, uid, sent.message_id, cfg(context).DELETE_AFTER_SECONDS)
            # Small pause reduces the chance of Telegram flood limits for larger batches.
            await asyncio.sleep(0.25)
        if delivered:
            d.count_download(uid)  # One complete batch consumes one free download.
        await reply_message.reply_text(
            f"✅ <b>BATCH DELIVERED</b>\n\n📁 {batch_doc.get('name', 'Your batch')}\n📦 Files sent: {delivered}/{len(batch_doc.get('items', []))}\n\nEach file message will be deleted after {cfg(context).DELETE_AFTER_SECONDS} seconds. Save them in time.",
            parse_mode=ParseMode.HTML)
    except Exception:
        log.exception("Batch delivery failed after %s files", delivered)
        if delivered:
            d.count_download(uid)
            await reply_message.reply_text(
                f"⚠️ <b>PARTIAL BATCH DELIVERY</b>\n\nDelivered {delivered}/{len(batch_doc.get('items', []))} files. This batch counts as one download. Please contact the owner if files are missing.",
                parse_mode=ParseMode.HTML)
        else:
            await reply_message.reply_text("⚠️ Couldn't deliver this batch right now. Please try again later.")

async def send_file(context, chat_id, item):
    fid, typ = item["file_id"], item["file_type"]
    cap = item.get("caption") or f"📁 <b>{item.get('name','Your file')}</b>"
    kwargs = {"chat_id": chat_id, "caption": cap, "parse_mode": ParseMode.HTML}
    if typ == "document": return await context.bot.send_document(document=fid, **kwargs)
    if typ == "video": return await context.bot.send_video(video=fid, **kwargs)
    if typ == "audio": return await context.bot.send_audio(audio=fid, **kwargs)
    if typ == "animation": return await context.bot.send_animation(animation=fid, **kwargs)
    if typ == "photo": return await context.bot.send_photo(photo=fid, **kwargs)
    if typ == "voice": return await context.bot.send_voice(voice=fid, **kwargs)
    raise ValueError("Unsupported file type")

async def schedule_delete(context, chat_id, message_id, seconds):
    async def later():
        await asyncio.sleep(seconds)
        try: await context.bot.delete_message(chat_id, message_id)
        except Exception as e: log.info("Auto-delete skipped: %s", e)
    context.application.create_task(later())

async def batch(update, context):
    if not is_admin(update.effective_user.id, context):
        return
    if context.user_data.get("active_batch"):
        await update.message.reply_text("⚠️ A batch is already in progress. Upload its files, then use /done or /cancel.")
        return
    title = " ".join(context.args).strip() if context.args else "My Batch"
    context.user_data["active_batch"] = {"name": title[:100], "items": []}
    await update.message.reply_text(
        f"📦 <b>BATCH UPLOAD STARTED</b>\n\nTitle: <b>{title[:100]}</b>\n\nNow send your files one by one. When finished, send /done.\nUse /cancel to discard this batch.\n\nMaximum: {MAX_BATCH_FILES} files.",
        parse_mode=ParseMode.HTML)

async def done(update, context):
    if not is_admin(update.effective_user.id, context):
        return
    active = context.user_data.get("active_batch")
    if not active:
        await update.message.reply_text("No active batch. Start one with /batch Season 1")
        return
    items = active.get("items", [])
    if not items:
        await update.message.reply_text("Your batch is empty. Send at least one file, or use /cancel.")
        return
    code = make_code()
    doc = {"code": code, "name": active["name"], "items": items,
           "created_by": update.effective_user.id, "created_at": datetime.now(timezone.utc)}
    db(context).add_batch(doc)
    context.user_data.pop("active_batch", None)
    me = await context.bot.get_me()
    link = f"https://t.me/{me.username}?start=batch_{code}"
    await update.message.reply_text(
        f"✅ <b>BATCH SAVED</b>\n\n📁 {doc['name']}\n📦 Files: {len(items)}\n\n🔗 <code>{link}</code>",
        parse_mode=ParseMode.HTML,
        reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("🔗 Open Batch Link", url=link)]])
    )

async def upload_file(update, context):
    uid = update.effective_user.id
    if not is_admin(uid, context):
        return
    m = update.message
    fid, typ, default_name = file_id_from_message(m)
    if not fid:
        if context.user_data.get("active_batch"):
            await update.message.reply_text("Please send a supported media file, or use /done to finish /cancel to discard.")
        elif context.user_data.get("awaiting_name"):
            context.user_data["pending_name"] = m.text.strip()
            context.user_data["awaiting_name"] = False
            await update.message.reply_text("Now send the file you want to save.")
        else:
            await update.message.reply_text("Send a video, document, audio, photo, animation or voice message to upload.")
        return

    active = context.user_data.get("active_batch")
    if active is not None:
        if len(active["items"]) >= MAX_BATCH_FILES:
            await update.message.reply_text(f"⚠️ Batch limit reached ({MAX_BATCH_FILES} files). Send /done to create the link.")
            return
        active["items"].append({
            "name": default_name, "file_id": fid, "file_type": typ,
            "caption": m.caption_html or ""
        })
        await m.reply_text(f"➕ Added to <b>{active['name']}</b>\nFiles in batch: {len(active['items'])}/{MAX_BATCH_FILES}\nSend next file or /done.", parse_mode=ParseMode.HTML)
        return

    name = context.user_data.pop("pending_name", None) or default_name
    code = make_code()
    doc = {"code": code, "name": name, "file_id": fid, "file_type": typ,
           "caption": m.caption_html or "", "created_by": uid, "created_at": datetime.now(timezone.utc)}
    db(context).add_file(doc)
    me = await context.bot.get_me()
    link = f"https://t.me/{me.username}?start=f_{code}"
    await m.reply_text(f"✅ <b>FILE SAVED</b>\n\n📁 {name}\n🔗 <code>{link}</code>\n\nUse /genlink to create another link for this file.", parse_mode=ParseMode.HTML,
                       reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("🔗 Open File Link", url=link)]]))

async def alive(update, context):
    await update.message.reply_text("🟢 <b>RO FILE BOT IS ALIVE</b>\nAll systems responding.", parse_mode=ParseMode.HTML)
async def wantcheck(update, context): await alive(update, context)
async def help_cmd(update, context):
    await update.message.reply_text(
        "🧭 <b>RO FILE BOT COMMANDS</b>\n\n"
        "/start — Open menu\n/alive — Check bot status\n/wantCheck — Check status\n"
        "/genlink — Generate link for a saved file\n/batch TITLE — Start multi-file batch\n/done — Finish batch and generate one link\n/cancel — Discard active batch\n"
        "/universal_link — Universal link\n/special_link — Special link\n/shortener — Shorten a URL\n"
        "/store — Save a message\n/store_channel — Save a channel post (forward it)\n"
        "/files — List files\n/deletefile CODE — Delete file\n/settings — Settings\n"
        "/stats — Statistics\n/users — User count\n/broadcast — Broadcast (admin)\n"
        "/addpremium USER_ID DAYS — Grant Premium\n/remove_premium USER_ID — Remove Premium\n",
        parse_mode=ParseMode.HTML)
async def callback(update, context):
    q = update.callback_query; await q.answer()
    uid = q.from_user.id
    data = q.data
    if data == "home":
        await q.edit_message_text("✨ <b>RO FILE BOT</b>\nChoose an option:", parse_mode=ParseMode.HTML, reply_markup=home_keyboard())
    elif data == "help":
        await q.edit_message_text("Use /help to see all available commands.", reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("⬅️ Back", callback_data="home")]]))
    elif data == "premium":
        await q.edit_message_text("💎 <b>PREMIUM MEMBERSHIP</b>\n\nUnlimited downloads and no daily free limit.\nContact the owner to activate.", parse_mode=ParseMode.HTML, reply_markup=premium_keyboard(context))
    elif data == "status":
        used = db(context).downloads_used(uid)
        tier = "PREMIUM" if db(context).is_premium(uid) else "FREE"
        await q.edit_message_text(f"📊 <b>YOUR STATUS</b>\n\nMembership: {tier}\nDownloads today: {used}/{cfg(context).FREE_DAILY_LIMIT}", parse_mode=ParseMode.HTML, reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("⬅️ Back", callback_data="home")]]))
    elif data == "myfiles":
        await q.edit_message_text("Your download links remain available in the original chats. Use /start with a file link to retrieve one.")
    elif data.startswith("verify:"):
        payload = data.split(":", 1)[1]
        if await check_join(update, context, uid):
            await q.edit_message_text("✅ Membership verified. Sending your download…")
            if payload.startswith("batch_"):
                await deliver_batch_to_chat(context, uid, payload[6:], q.message)
            elif payload.startswith("f_"):
                await deliver_file_from_callback(q, context, payload[2:])
            else:
                await q.message.reply_text("Invalid download link.")
        else:
            await q.answer("You haven't joined the channel yet.", show_alert=True)

async def deliver_file_from_callback(q, context, code):
    uid = q.from_user.id; d = db(context); item = d.get_file(code)
    if not item:
        await q.message.reply_text("❌ File not found."); return
    if not d.can_download(uid, cfg(context).FREE_DAILY_LIMIT):
        await q.message.reply_text("🚫 Daily limit reached. Contact " + cfg(context).PREMIUM_CONTACT, reply_markup=premium_keyboard(context)); return
    try:
        sent = await send_file(context, uid, item); d.count_download(uid)
        await schedule_delete(context, uid, sent.message_id, cfg(context).DELETE_AFTER_SECONDS)
    except Exception:
        log.exception("Callback delivery failed"); await q.message.reply_text("Delivery failed. Please retry.")
async def stats(update, context):
    if not is_admin(update.effective_user.id, context): return
    d=db(context); await update.message.reply_text(f"📊 Users: {d.db.users.count_documents({})}\nFiles: {d.db.files.count_documents({})}\nBatches: {d.db.batches.count_documents({})}\nPremium: {d.db.users.count_documents({'premium': True})}")
async def users(update, context):
    if not is_admin(update.effective_user.id, context): return
    await update.message.reply_text(f"👥 Registered users: {db(context).db.users.count_documents({})}")
async def broadcast(update, context):
    if not is_admin(update.effective_user.id, context): return
    if not update.message.reply_to_message:
        await update.message.reply_text("Reply to the message you want to broadcast with /broadcast.")
        return
    ok=bad=0
    for u in db(context).users_cursor():
        try:
            await update.message.reply_to_message.copy(chat_id=u["user_id"]); ok+=1
        except Exception: bad+=1
    await update.message.reply_text(f"📢 Broadcast finished.\nSent: {ok}\nFailed: {bad}")
async def settings_cmd(update, context):
    if not is_admin(update.effective_user.id, context): return
    await update.message.reply_text(f"⚙️ SETTINGS\nForce join: {cfg(context).FORCE_JOIN_CHANNEL}\nDaily limit: {cfg(context).FREE_DAILY_LIMIT}\nAuto-delete: {cfg(context).DELETE_AFTER_SECONDS}s\nPremium contact: {cfg(context).PREMIUM_CONTACT}")
async def setchannel(update, context):
    if not is_admin(update.effective_user.id, context): return
    await update.message.reply_text("Change FORCE_JOIN_CHANNEL and FORCE_JOIN_URL in your hosting environment, then restart.")
async def addpremium(update, context):
    if not is_admin(update.effective_user.id, context): return
    try:
        uid=int(context.args[0]); days=int(context.args[1]) if len(context.args)>1 else 30
        until=db(context).grant_premium(uid, days)
        await update.message.reply_text(f"💎 Premium granted to {uid} for {days} days. Expires: {until:%Y-%m-%d %H:%M} UTC")
    except Exception: await update.message.reply_text("Usage: /addpremium USER_ID DAYS")
async def removepremium(update, context):
    if not is_admin(update.effective_user.id, context): return
    try: uid=int(context.args[0]); db(context).remove_premium(uid); await update.message.reply_text("Premium removed.")
    except Exception: await update.message.reply_text("Usage: /remove_premium USER_ID")
async def premium(update, context):
    await update.message.reply_text("💎 Premium gives unlimited daily downloads.\nContact " + cfg(context).PREMIUM_CONTACT, reply_markup=premium_keyboard(context))
async def genlink(update, context):
    if not is_admin(update.effective_user.id, context): return
    if not context.args:
        await update.message.reply_text("Usage: /genlink FILE_CODE\nFind codes with /files."); return
    item=db(context).get_file(context.args[0])
    if not item: await update.message.reply_text("File code not found."); return
    me=await context.bot.get_me(); link=f"https://t.me/{me.username}?start=f_{item['code']}"
    await update.message.reply_text(f"🔗 {link}", reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("Open link", url=link)]]))
async def listfiles(update, context):
    if not is_admin(update.effective_user.id, context): return
    items=db(context).all_files()
    if not items: await update.message.reply_text("No files uploaded yet."); return
    lines=[f"• <code>{x['code']}</code> — {x['name']}" for x in items]
    await update.message.reply_text("📂 <b>FILES</b>\n\n"+"\n".join(lines), parse_mode=ParseMode.HTML)
async def deletefile(update, context):
    if not is_admin(update.effective_user.id, context): return
    if not context.args: await update.message.reply_text("Usage: /deletefile CODE"); return
    n=db(context).delete_file(context.args[0]); await update.message.reply_text("🗑️ Deleted." if n else "Code not found.")
async def universal_link(update, context):
    await update.message.reply_text("Send /genlink FILE_CODE to create a universal deep link for a saved file.")
async def special_link(update, context):
    await update.message.reply_text("Special links will be enabled with per-link expiry and usage limits in the next module.")
async def shortener(update, context):
    await update.message.reply_text("Usage: /shortener https://example.com\nExternal shortening provider integration will be configured in the next module.")
async def store(update, context):
    if not is_admin(update.effective_user.id, context): return
    if not update.message.reply_to_message:
        await update.message.reply_text("Reply to a message with /store to save it."); return
    code=make_code()
    copied=await update.message.reply_to_message.copy(chat_id=update.effective_chat.id)
    db(context).add_message({"code":code,"message_id":copied.message_id,"chat_id":update.effective_chat.id,"created_at":datetime.now(timezone.utc)})
    me=await context.bot.get_me(); link=f"https://t.me/{me.username}?start=m_{code}"
    await update.message.reply_text(f"✅ Saved message link: {link}")
async def store_channel(update, context):
    await update.message.reply_text("Forward the channel post to this bot, then reply to it with /store. The bot must be able to access the forwarded content.")
async def deliver_message(update, context, code):
    item=db(context).get_message(code)
    if not item: await update.message.reply_text("Message link invalid."); return
    try:
        copied=await context.bot.copy_message(chat_id=update.effective_chat.id, from_chat_id=item["chat_id"], message_id=item["message_id"])
        await schedule_delete(context, update.effective_chat.id, copied.message_id, cfg(context).DELETE_AFTER_SECONDS)
    except Exception: await update.message.reply_text("Could not retrieve this saved message.")
async def cancel(update, context):
    if context.user_data.pop("active_batch", None) is not None:
        await update.message.reply_text("🗑️ Active batch discarded. No link was created.")
    else:
        await update.message.reply_text("No active batch to cancel.")
