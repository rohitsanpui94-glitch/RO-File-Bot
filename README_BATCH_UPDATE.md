# RO File Bot — Multi-file batch links added

This update adds multi-file batch uploads to the existing RO File Bot while preserving individual file links and existing user, Premium, force-join, download-limit and auto-delete behavior.

## New admin workflow
1. Open the bot's private chat.
2. Send `/batch Season 1` (replace the title as needed).
3. Upload episodes/files one by one (up to 50 per batch).
4. Send `/done` to save the batch and generate one link.
5. Share the generated `https://t.me/BOT_USERNAME?start=batch_CODE` link.
6. Use `/cancel` to discard an unfinished batch.

The recipient must join the configured force-join channel. A completed batch counts as one free download, regardless of how many files it contains. Each delivered media message is auto-deleted using `DELETE_AFTER_SECONDS`.

## Important behavior
- Existing single-file links (`?start=f_CODE`) continue to work.
- Batch links use `?start=batch_CODE`.
- Batch metadata and Telegram file IDs are stored in MongoDB's `batches` collection; no media bytes are stored on the host.
- An in-progress upload is kept in the bot's in-memory user session. If the bot restarts before `/done`, that unfinished batch must be uploaded again. Once `/done` succeeds, the batch is stored persistently in MongoDB.
- Maximum batch size is 50 media items to avoid excessively large sends.
- Supported batch media: document, video, audio, photo, animation and voice.

## Installation
Replace these three files in your existing GitHub repository with the versions from this update:
- `main.py`
- `handlers.py`
- `database.py`

Do not replace `config.py`, `requirements.txt`, or your hosting environment variables. Commit the three files, then restart/redeploy the existing FadeHost service.

## Test checklist
- Upload one individual file and confirm its old `f_CODE` link still works.
- Send `/batch Test Season`, upload two small files, and send `/done`.
- Open the generated batch link from a different Telegram account that has joined the force-join channel.
- Confirm both files arrive, the batch consumes one free download, and each file message is deleted after the configured delay.

This source update is syntax-checked. A live Telegram + MongoDB + FadeHost test still needs to be performed with your credentials.
