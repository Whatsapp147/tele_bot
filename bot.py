"""
Telegram video downloader bot
-------------------------------------
🔹 المتطلبات:
- Python 3.10+
- python-telegram-bot >=20
- yt-dlp

🔹 التثبيت:
pip install python-telegram-bot --upgrade
pip install yt-dlp

🔹 التشغيل:
1. حط التوكن في BOT_TOKEN أو متغير البيئة TELEGRAM_BOT_TOKEN.
2. شغل الكود: python bot.py
"""

import os
import logging
import tempfile
import shutil
import asyncio
from pathlib import Path

from telegram import Update
from telegram.constants import ChatAction
from telegram.ext import (
    ApplicationBuilder,
    CommandHandler,
    MessageHandler,
    ContextTypes,
    filters,
)
import yt_dlp

# ===== إعدادات =====
BOT_TOKEN = "8412594170:AAGw4J4qSxxDD0AbOFJ-Uz8uuJkv9xa-61U"
MAX_FILESIZE_BYTES = int(os.environ.get("MAX_FILESIZE_BYTES", 50 * 1024 * 1024))  # 50 ميجا
DOWNLOAD_TIMEOUT = int(os.environ.get("DOWNLOAD_TIMEOUT", 300))
TMP_BASE_DIR = os.environ.get("TMP_BASE_DIR", "")
# ====================

logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO,
)
logger = logging.getLogger(__name__)


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await update.message.reply_text(
        "أهلًا! ابعتلي رابط الفيديو وأنا هنزله ليك 💪\n(الحد الأقصى للحجم هو {} ميجا)".format(
            MAX_FILESIZE_BYTES // (1024 * 1024)
        )
    )


async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await update.message.reply_text(
        "ابعت رابط واحد في رسالة، والبوت هيحاول ينزل الفيديو بإستخدام yt-dlp 🔽"
    )


def find_downloaded_file(tmpdir: str) -> Path | None:
    p = Path(tmpdir)
    files = list(p.glob("**/*"))
    files = [f for f in files if f.is_file()]
    if not files:
        return None
    files.sort(key=lambda f: f.stat().st_size, reverse=True)
    return files[0]


async def download_with_yt_dlp(url: str, tmpdir: str, max_filesize_bytes: int) -> Path | None:
    ydl_opts = {
        "outtmpl": os.path.join(tmpdir, "%(title).200s.%(ext)s"),
        "format": "bestvideo[ext=mp4]+bestaudio[ext=m4a]/best",
        "merge_output_format": "mp4",
        "noplaylist": True,
        "max_filesize": max_filesize_bytes,
        "quiet": True,
        "no_warnings": True,
    }

    loop = asyncio.get_event_loop()

    def run_ydl():
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            return ydl.extract_info(url, download=True)

    await asyncio.wait_for(loop.run_in_executor(None, run_ydl), timeout=DOWNLOAD_TIMEOUT)
    downloaded = find_downloaded_file(tmpdir)
    return downloaded


async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    msg = update.message
    if not msg or not msg.text:
        return

    url = msg.text.strip()

    if not (url.startswith("http://") or url.startswith("https://")):
        await msg.reply_text("ابعتلي رابط صحيح يبدأ بـ http:// أو https://")
        return

    await msg.reply_text("⏳ جاري التحميل، استنى لحظة...")

    tmpdir = tempfile.mkdtemp(dir=TMP_BASE_DIR if TMP_BASE_DIR else None)
    logger.info("Using tempdir %s", tmpdir)

    try:
        await context.bot.send_chat_action(chat_id=msg.chat_id, action=ChatAction.TYPING)

        downloaded = await download_with_yt_dlp(url, tmpdir, MAX_FILESIZE_BYTES)

        if not downloaded:
            await msg.reply_text("⚠️ لم أجد ملف بعد التحميل. تأكد إن الرابط لفيديو مباشر.")
            return

        size = downloaded.stat().st_size
        logger.info("Downloaded file %s size=%d", downloaded, size)

        if size > MAX_FILESIZE_BYTES:
            await msg.reply_text(
                f"❌ حجم الملف ({size // (1024*1024)} ميجا) أكبر من الحد المسموح ({MAX_FILESIZE_BYTES // (1024*1024)} ميجا)"
            )
            return

        await context.bot.send_chat_action(chat_id=msg.chat_id, action=ChatAction.UPLOAD_DOCUMENT)

        with open(downloaded, "rb") as fh:
            await context.bot.send_document(chat_id=msg.chat_id, document=fh, filename=downloaded.name)

        await msg.reply_text("✅ تم الإرسال — استمتع بالمشاهدة 🎬")

    except asyncio.TimeoutError:
        await msg.reply_text("⏰ انتهى وقت التحميل، الفيديو بطئ جدًا أو كبير.")
    except Exception as e:
        logger.exception("Unexpected error")
        await msg.reply_text(f"❌ حصل خطأ أثناء التحميل: {e}")
    finally:
        try:
            shutil.rmtree(tmpdir)
            logger.info("Cleaned tempdir %s", tmpdir)
        except Exception:
            logger.exception("Failed to remove tempdir %s", tmpdir)


def main() -> None:
    if not BOT_TOKEN or BOT_TOKEN == "ضع_التوكن_هنا":
        raise SystemExit("⚠️ من فضلك ضيف توكن البوت في المتغير BOT_TOKEN")

    app = ApplicationBuilder().token(BOT_TOKEN).build()

    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("help", help_command))
    app.add_handler(MessageHandler(filters.TEXT & (~filters.COMMAND), handle_message))

    logger.info("Bot started")
    app.run_polling()


if __name__ == "__main__":
    main()
