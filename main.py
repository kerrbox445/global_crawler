"""
Telegram Community Crawler, entry point.

Listens to every group the bot is admin in and records:
    - members joining, leaving and getting banned
    - messages (metadata, plus AI sentiment and topic mentions)
    - message edits, bot added / removed

Every day at REPORT_TIME it sends a community health report to the admin chat
and exports the previous day as JSON Lines (optionally to S3).

Admin commands:
    /report [YYYY-MM-DD]   report for a day (default today so far)
    /export [YYYY-MM-DD]   export a day and send the file
"""

from datetime import date

from telegram import Chat, Update
from telegram.ext import Application, ChatMemberHandler, CommandHandler, ContextTypes, MessageHandler, filters

from modules import database_handler
from modules.analysis_queue import AnalysisJob, AnalysisQueue
from modules.constants import (
    ADMIN_CHAT_ID,
    ADMIN_USER_IDS,
    MIN_MESSAGE_LENGTH_FOR_AI,
    REPORT_TIME,
    STORE_MESSAGE_TEXT,
    TELEGRAM_BOT_TOKEN,
    logger,
)
from modules.export_handler import upload_to_s3, write_jsonl
from modules.keyword_handler import KeywordMatcher
from modules.member_events import classify_member_event, extract_status_change
from modules.report_handler import format_report, summarize_events
from modules.sentiment_handler import SentimentAnalyzer
from modules.utils import local_day_bounds_utc, today, utc_now_iso, yesterday

GROUP_TYPES = {Chat.GROUP, Chat.SUPERGROUP}


# --- HELPERS ---

def is_admin(update: Update) -> bool:
    return update.effective_user is not None and update.effective_user.id in ADMIN_USER_IDS


def parse_day_arg(args: list[str], default: date) -> date | None:
    if not args:
        return default
    try:
        return date.fromisoformat(args[0])
    except ValueError:
        return None


def build_report(day: date) -> tuple[list[dict], str]:
    start, end = local_day_bounds_utc(day)
    events = database_handler.get_events_between(start, end)
    return events, format_report(summarize_events(events), day.isoformat())


# --- EVENT HANDLERS ---

async def track_bot_membership(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Bot added to or removed from a group."""
    result = extract_status_change(update.my_chat_member)
    chat = update.effective_chat
    if result is None or chat.type not in GROUP_TYPES:
        return

    was_member, is_member = result
    if was_member == is_member:
        return

    event_type = "bot_added" if is_member else "bot_removed"
    database_handler.record_event(chat.id, chat.title, update.effective_user.id, event_type, {}, utc_now_iso())
    logger.info(f"{event_type} in {chat.title} by {update.effective_user.id}")


async def track_members(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Members joining, leaving or getting banned."""
    result = extract_status_change(update.chat_member)
    if result is None:
        return

    new_member = update.chat_member.new_chat_member
    event_type = classify_member_event(*result, new_status=new_member.status)
    if event_type is None:
        return

    chat = update.effective_chat
    # for bans, effective_user is the admin who did it, the target is new_member.user
    details = {"by_user_id": update.effective_user.id} if event_type == "user_banned" else {}
    database_handler.record_event(chat.id, chat.title, new_member.user.id, event_type, details, utc_now_iso())
    logger.info(f"{event_type}: {new_member.user.id} in {chat.title}")


async def track_message(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Group text messages: store metadata, queue the AI analysis."""
    message = update.effective_message
    chat = update.effective_chat
    if message is None or message.text is None or chat.type not in GROUP_TYPES:
        return

    details = {"message_id": message.message_id, "length": len(message.text)}
    if message.reply_to_message:
        details["reply_to"] = message.reply_to_message.message_id
    if STORE_MESSAGE_TEXT:
        details["text"] = message.text

    user_id = update.effective_user.id if update.effective_user else None
    event_id = database_handler.record_event(chat.id, chat.title, user_id, "message", details, utc_now_iso())

    # the text goes to the queue in memory only, it's never saved unless STORE_MESSAGE_TEXT=true
    if len(message.text) >= MIN_MESSAGE_LENGTH_FOR_AI:
        context.bot_data["analysis_queue"].submit(AnalysisJob(event_id=event_id, text=message.text))


async def track_edit(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Edited messages. Telegram only sends the new version, so we log that an edit happened."""
    message = update.edited_message
    chat = update.effective_chat
    if message is None or chat.type not in GROUP_TYPES:
        return

    user_id = update.effective_user.id if update.effective_user else None
    database_handler.record_event(chat.id, chat.title, user_id, "message_edited",
                                  {"message_id": message.message_id}, utc_now_iso())


# --- COMMAND HANDLERS ---

async def report_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """/report [YYYY-MM-DD]"""
    if not is_admin(update):
        return

    day = parse_day_arg(context.args, default=today())
    if day is None:
        await update.message.reply_text("Usage: /report or /report 2026-12-01")
        return

    _, report = build_report(day)
    queue: AnalysisQueue = context.bot_data["analysis_queue"]
    report += f"\n\n<i>Analysis queue: {queue.queue.qsize()} pending, {queue.dropped} dropped</i>"
    await update.message.reply_text(report, parse_mode="HTML")


async def export_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """/export [YYYY-MM-DD]"""
    if not is_admin(update):
        return

    day = parse_day_arg(context.args, default=today())
    if day is None:
        await update.message.reply_text("Usage: /export or /export 2026-12-01")
        return

    events, _ = build_report(day)
    path = write_jsonl(events, day.isoformat())
    with open(path, "rb") as f:
        await update.message.reply_document(f, filename=f"events_{day.isoformat()}.jsonl",
                                            caption=f"{len(events)} events")


# --- SCHEDULED JOBS ---

async def daily_job(context: ContextTypes.DEFAULT_TYPE) -> None:
    """Yesterday's report to the admin chat + export (+ S3 if configured)."""
    day = yesterday()
    events, report = build_report(day)

    path = write_jsonl(events, day.isoformat())
    try:
        upload_to_s3(path, day.isoformat())
    except Exception as e:
        logger.error(f"S3 upload failed: {e}")
        report += "\n\n⚠️ S3 upload failed, see logs"

    if ADMIN_CHAT_ID:
        await context.bot.send_message(ADMIN_CHAT_ID, report, parse_mode="HTML")
    logger.info(f"Daily job done for {day}")


async def error_handler(update: object, context: ContextTypes.DEFAULT_TYPE) -> None:
    logger.error(f"Update {update} caused error: {context.error}")


# --- LIFECYCLE ---

async def post_init(application: Application) -> None:
    queue = AnalysisQueue(matcher=KeywordMatcher.from_config(), analyzer=SentimentAnalyzer())
    queue.start()
    application.bot_data["analysis_queue"] = queue


async def post_shutdown(application: Application) -> None:
    await application.bot_data["analysis_queue"].stop()


def main() -> None:
    if not TELEGRAM_BOT_TOKEN:
        raise SystemExit("Set TELEGRAM_BOT_TOKEN in .env (see .env.example)")

    database_handler.init_db()

    application = (
        Application.builder()
        .token(TELEGRAM_BOT_TOKEN)
        .post_init(post_init)
        .post_shutdown(post_shutdown)
        .build()
    )

    application.add_handler(ChatMemberHandler(track_bot_membership, ChatMemberHandler.MY_CHAT_MEMBER))
    application.add_handler(ChatMemberHandler(track_members, ChatMemberHandler.CHAT_MEMBER))
    application.add_handler(CommandHandler("report", report_command))
    application.add_handler(CommandHandler("export", export_command))
    application.add_handler(MessageHandler(filters.UpdateType.EDITED_MESSAGE, track_edit))
    application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND & ~filters.UpdateType.EDITED, track_message))
    application.add_error_handler(error_handler)

    application.job_queue.run_daily(daily_job, time=REPORT_TIME, name="daily_report")

    logger.info(f"Crawler started, daily report at {REPORT_TIME.strftime('%H:%M')}")
    # chat_member updates are not sent by default, ALL_TYPES turns them on
    application.run_polling(allowed_updates=Update.ALL_TYPES)


if __name__ == "__main__":
    main()
