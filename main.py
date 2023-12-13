from telegram import Update, Bot
from telegram.ext import Updater, CommandHandler, MessageHandler, Filters, Updater, CommandHandler, CallbackContext
from modules.constants import BOT_API_KEY, root_users
from modules.database_handler import record_event
from modules.utils import logger
from datetime import datetime
from modules.s3_data_sync import s3_sync


def start(update: Update, context: CallbackContext) -> None:
    update.message.reply_text('Hello! I am your bot.')


def handle_text(update: Update, context: CallbackContext) -> None:
    try:
        if update.message.from_user.is_bot:
            return
    except AttributeError:
        if update.message.reply_to_message:
            replied_message = update.message.reply_to_message
            replied_text = replied_message.text
            replied_user_id = replied_message.from_user.id
            replied_username = replied_message.from_user.username
            chat_id = update.message.chat_id
            event_type = "text_message_reply"
            event_details = f"text, {replied_text}"
            event_handle = replied_username
            record_event(chat_id, replied_user_id, event_type, event_details, event_handle)
            logger.info(f"{event_type}, {chat_id}, {replied_user_id}, {event_details}, {event_handle}")
            return

    text = update.message.text
    if text.startswith('/'):
        text = ' '.join(text.split(' ')[1:])
    chat_id = update.message.chat_id
    user_id = update.message.from_user.id
    event_type = "text_message"
    event_handle = update.message.from_user.username
    event_details = f"text, {text}"
    record_event(chat_id, user_id, event_type, event_details, event_handle)
    logger.info(f"{event_type}, {chat_id}, {user_id}, {event_details}, {event_handle}")


def handle_join(update: Update, context: CallbackContext) -> None:
    for member in update.message.new_chat_members:

        chat_id = update.message.chat_id
        user_id = member.id
        from_id = update.message.from_user.id
        if from_id != user_id:
            event_type = "user_added"
            event_details = f'added_by, {from_id}, join_date, {datetime.now()}'
        else:
            event_type = "user_join"
            event_details = f'join_date, {datetime.now()}'

        event_handle = update.message.chat.username

        record_event(chat_id, user_id, event_type, event_details, event_handle)
        logger.info(f"{event_type}, {chat_id}, {user_id}, {event_details}, {event_handle}")


def handle_leave_or_kick(update: Update, context: CallbackContext) -> None:
    left_member = update.message.left_chat_member
    initiator = update.message.from_user
    chat_id = update.message.chat_id
    user_id = left_member.id
    if left_member:
        if left_member.id == initiator.id:
            event_type = "user_leave"
            event_details = f'left_date, {datetime.now()}'
            event_handle = update.message.from_user.username
            record_event(chat_id, user_id, event_type, event_details, event_handle)
            logger.info(f"{event_type}, {chat_id}, {user_id}, {event_details}, {event_handle}")
        else:
            event_type = "user_kick"
            event_handle = update.message.from_user.username
            event_details = f'kicked_by, {initiator.full_name}'
            record_event(chat_id, user_id, event_type, event_details, event_handle)
            logger.info(f"{event_type}, {chat_id}, {user_id}, {event_details}, {event_handle}")


def test_handle(update, _):
    if update.message.from_user.id in root_users:
        update.message.reply_text('Test ran:\n\n<b>Version: 0.31</b>', parse_mode='HTML')


def s3_sync_command(update, _):
    if update.message.from_user.id in root_users:
        # s3_sync()
        update.message.reply_text('Sync Ran!')


def error_handler(update, context):
    logger.error(f"Update message caused an error: {update}", exc_info=context.error)



def main():
    # Create the Updater and pass it your bot's token.
    updater = Updater(BOT_API_KEY, use_context=True)

    # Get the dispatcher to register handlers
    dp = updater.dispatcher

    # Register handlers
    dp.add_handler(CommandHandler("start", start))
    dp.add_handler(CommandHandler("sync", s3_sync_command))
    dp.add_handler(CommandHandler("test", test_handle))

    # dp.add_handler(MessageHandler(Filters.all, test_handle))
    dp.add_handler(MessageHandler(Filters.text & ~Filters.command, handle_text))
    dp.add_handler(MessageHandler(Filters.status_update.left_chat_member, handle_leave_or_kick))
    dp.add_handler(MessageHandler(Filters.status_update.new_chat_members, handle_join))
    dp.add_error_handler(error_handler)
    # job_queue = updater.job_queue
    # job_queue.run_repeating(callback=s3_sync, interval=21600, first=10)

    # Start the Bot
    updater.start_polling()

    updater.idle()


if __name__ == '__main__':
    main()
