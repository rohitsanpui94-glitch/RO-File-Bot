# RO File Bot

A separate Telegram file-delivery bot for use alongside RO Filter Bot V2.

## Current implementation
- Direct admin uploads for documents, videos, audio, photos, animations and voice messages.
- MongoDB file/user/download storage.
- Deep-link delivery (`/start f_CODE`).
- One required force-join channel.
- Three successful free deliveries per user per India calendar day.
- Premium users bypass the daily limit; owner grants premium manually.
- Delivered media message auto-deletes after 60 seconds.
- Inline-keyboard welcome menu, status and premium contact.
- Admin commands for stats, user count, broadcast, file listing and deletion.

## Important setup
1. Create a bot with @BotFather and copy its token.
2. Create MongoDB Atlas database and copy its connection URI.
3. Copy `.env.example` to `.env` locally, fill secrets, and do not upload `.env`.
4. Add the bot as an administrator to `@moviezone0073` with permission to view members / manage chat as needed. The bot must be able to call `getChatMember` reliably; make it an admin in the force-join channel.
5. Install dependencies: `pip install -r requirements.txt`
6. Run: `python main.py`

## Hosting environment variables
Set `BOT_TOKEN`, `OWNER_ID`, `MONGODB_URI`, `DB_NAME`, `FORCE_JOIN_CHANNEL`, `FORCE_JOIN_URL`, `PREMIUM_CONTACT`, `FREE_DAILY_LIMIT`, and `DELETE_AFTER_SECONDS`.

Suggested values:
- `OWNER_ID=7056932289`
- `FORCE_JOIN_CHANNEL=@moviezone0073`
- `FORCE_JOIN_URL=https://t.me/moviezone0073`
- `PREMIUM_CONTACT=@Vip_larka`
- `FREE_DAILY_LIMIT=3`
- `DELETE_AFTER_SECONDS=60`

## Admin workflow
- Send a file to the bot in its private chat.
- Bot replies with a deep link and a code.
- Add that link to the Download URL button in RO Filter Bot V2.
- `/files` lists saved file codes.
- `/genlink CODE` recreates the deep link.
- `/deletefile CODE` removes the file record.
- `/addpremium USER_ID DAYS` grants manual premium.
- `/remove_premium USER_ID` removes premium.
- `/broadcast` must be used as a reply to the message to broadcast.

## Notes and limitations
- Telegram file IDs are stored, not file bytes; Telegram retains the file on its infrastructure.
- The bot deletes the delivered media message after 60 seconds. It cannot prevent saving/forwarding before deletion.
- Premium payments are not automated; verify payment manually before granting premium.
- `/batch`, `/universal_link`, `/special_link`, `/shortener`, and full channel-post ingestion are scaffolding/next-phase features in this starter build, not fully implemented yet.
- The `/store` command saves a reply in the bot chat and produces a retrieval link. It is not a general channel archive.
- Do not upload `.env` or secrets to GitHub.
