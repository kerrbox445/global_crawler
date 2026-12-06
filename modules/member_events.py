"""
Turns Telegram ChatMemberUpdated updates into simple event names.

Telegram doesn't send "user joined" or "user left", it sends the old and new
member status. These helpers work out what actually happened.
"""

from telegram import ChatMember, ChatMemberUpdated

MEMBER_STATUSES = {ChatMember.MEMBER, ChatMember.OWNER, ChatMember.ADMINISTRATOR}


def extract_status_change(update: ChatMemberUpdated) -> tuple[bool, bool] | None:
    """Returns (was_member, is_member), or None if membership didn't change."""
    status_change = update.difference().get("status")
    if status_change is None:
        return None

    old_is_member, new_is_member = update.difference().get("is_member", (None, None))
    old_status, new_status = status_change

    # a restricted user can still be a member
    was_member = old_status in MEMBER_STATUSES or (old_status == ChatMember.RESTRICTED and old_is_member is True)
    is_member = new_status in MEMBER_STATUSES or (new_status == ChatMember.RESTRICTED and new_is_member is True)
    return was_member, is_member


def classify_member_event(was_member: bool, is_member: bool, new_status: str) -> str | None:
    """Maps a status change to 'user_joined', 'user_left' or 'user_banned'."""
    if not was_member and is_member:
        return "user_joined"
    if was_member and not is_member:
        return "user_banned" if new_status == ChatMember.BANNED else "user_left"
    return None
