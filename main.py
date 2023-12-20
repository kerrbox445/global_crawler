from modules.s3_data_sync import s3_sync
from modules.constants import root_path, BOT_API_KEY, root_users, bot, LISTEN_GROUP
from datetime import datetime
from typing import Optional, Tuple
from modules.database_handler import record_event
from telegram import Chat, ChatMember, ChatMemberUpdated, Update
# from telegram.constants import ParseMode
from modules.utils import logger
from telegram.ext import (
    Application,
    ChatMemberHandler,
    CommandHandler,
    ContextTypes,
    MessageHandler,
    filters
)


def extract_status_change(chat_member_update: ChatMemberUpdated) -> Optional[Tuple[bool, bool]]:
    """Takes a ChatMemberUpdated instance and extracts whether the 'old_chat_member' was a member
    of the chat and whether the 'new_chat_member' is a member of the chat. Returns None, if
    the status didn't change.
    """
    status_change = chat_member_update.difference().get("status")
    old_is_member, new_is_member = chat_member_update.difference().get("is_member", (None, None))

    if status_change is None:
        return None

    old_status, new_status = status_change
    was_member = old_status in [
        ChatMember.MEMBER,
        ChatMember.OWNER,
        ChatMember.ADMINISTRATOR,
    ] or (old_status == ChatMember.RESTRICTED and old_is_member is True)
    is_member = new_status in [
        ChatMember.MEMBER,
        ChatMember.OWNER,
        ChatMember.ADMINISTRATOR,
    ] or (new_status == ChatMember.RESTRICTED and new_is_member is True)

    return was_member, is_member

# update track_chats() to record the chat_id, user_id, event_type, event_details, event_handle


async def track_chats(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Tracks the chats the bot is in."""
    result = extract_status_change(update.my_chat_member)
    if result is None:
        return
    was_member, is_member = result

    # Let's check who is responsible for the change
    cause_name = update.effective_user.full_name

    # Handle chat types differently:
    chat = update.effective_chat

    if chat.type in [Chat.GROUP, Chat.SUPERGROUP]:
        if not was_member and is_member:
            logger.info("%s added the bot to the group %s", cause_name, chat.title)
            await record_event(chat.id, update.effective_user.id, "user_added_bot", f'added_by, {cause_name}, join_date, {datetime.now()}', chat.title)
            context.bot_data.setdefault("group_ids", set()).add(chat.id)
        elif was_member and not is_member:
            logger.info("%s removed the bot from the group %s", cause_name, chat.title)
            await record_event(chat.id, update.effective_user.id, "user_removed_bot", f'removed_by, {cause_name}, left_date, {datetime.now()}', chat.title)
            context.bot_data.setdefault("group_ids", set()).discard(chat.id)


async def new_chat_members(update: Update, _) -> None:
    """Handles new chat members (including bans)."""
    result = extract_status_change(update.chat_member)
    if result is None:
        return

    was_member, is_member = result

    member_name = update.chat_member.new_chat_member.user.full_name
    is_banned = update.chat_member.new_chat_member.status == "kicked"

    if not was_member and is_member and not is_banned:
        # user joined
        await record_event(update.effective_chat.id, update.effective_user.id, "user_joined", f'join_date, {datetime.now()}', update.effective_chat.title)
        logger.info("%s joined the chat %s", member_name, update.effective_chat.title)
    elif was_member and not is_member and is_banned:
        # User was banned
        await record_event(update.effective_chat.id, update.effective_user.id, "user_banned", f'ban_date, {datetime.now()}', update.effective_chat.title)
        logger.info("%s was banned in the chat %s", member_name, update.effective_chat.title)
    elif was_member and not is_member and not is_banned:
        # user left
        await record_event(update.effective_chat.id, update.effective_user.id, "user_left", f'left_date, {datetime.now()}', update.effective_chat.title)
        logger.info("%s left the chat %s", member_name, update.effective_chat.title)


async def handle_text_message(update: Update, _) -> None:
    """Handle text messages."""
    user_name = update.effective_user.full_name
    message_text = update.message.text
    logger.info("Received message from %s: %s", user_name, message_text)

    await record_event(update.effective_chat.id, update.effective_user.id, "text_message", f'text, {message_text}', update.effective_user.username)
    # handle message edits
    if update.edited_message:
        chat_id = update.edited_message.chat.id
        user_id = update.edited_message.from_user.id
        event_type = "message_edit"
        old_message = update.edited_message.reply_to_message.text
        new_message = update.edited_message.text
        event_handle = update.edited_message.from_user.username
        event_details = f"message_edit, old_message, {old_message}, new_message, {new_message}"
        await record_event(chat_id, user_id, event_type, event_details, event_handle)
        logger.info(f"{event_type}, {chat_id}, {user_id}, {event_details}, {event_handle}")
        return


async def sync_command(update: Update, _) -> None:
    """Handle the /sync command."""

    if update.message.chat.type in [Chat.GROUP, Chat.SUPERGROUP] and update.message.from_user.id in root_users:

        user_name = update.effective_user.full_name
        logger.info("%s initiated a sync operation", user_name)

        # Send a response message
        await update.message.reply_text("Synchronization process started!")


async def v_command(update: Update, _) -> None:
    """Handle the /version command."""
    if update.message.chat.type != Chat.GROUP and update.message.from_user.id in root_users:
        user_name = update.effective_user.full_name
        logger.info("%s initiated a version check", user_name)
        version = "0.4"
        # Send a response message
        await update.message.reply_text(f"Version: {version}")


def error_handler(update, context):
    """Log Errors caused by Updates."""
    logger.warning('Update "%s" caused error "%s"', update, context.error)
    bot.send_message(LISTEN_GROUP, update)



def main() -> None:
    """Start the bot."""
    # Create the Application and pass it your bot's token.
    application = Application.builder().token(BOT_API_KEY).build()

    # Keep track of which chats the bot is in
    application.add_handler(ChatMemberHandler(track_chats, ChatMemberHandler.MY_CHAT_MEMBER))

    # Handle members joining/leaving chats.
    application.add_handler(ChatMemberHandler(new_chat_members,
                                              ChatMemberHandler.CHAT_MEMBER & ChatMemberHandler.ANY_CHAT_MEMBER & ~ChatMemberHandler.MY_CHAT_MEMBER))

    # Handle normal messages
    application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_text_message))

    # Handle errors
    application.add_error_handler(error_handler)

    application.add_handler(CommandHandler("sync", sync_command))
    application.add_handler(CommandHandler("version", v_command))

    # set a sync job every 6 hours
    job_queue = application.job_queue
    job_queue.run_repeating(s3_sync, interval=21600, first=0)


    # Run the bot until the user presses Ctrl-C
    # We pass 'allowed_updates' handle *all* updates including `chat_member` updates
    # To reset this, simply pass `allowed_updates=[]`
    application.run_polling(allowed_updates=Update.ALL_TYPES)


if __name__ == "__main__":
    main()
