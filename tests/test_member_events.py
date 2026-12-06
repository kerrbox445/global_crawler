from telegram import ChatMember

from modules.member_events import classify_member_event


def test_join():
    assert classify_member_event(False, True, ChatMember.MEMBER) == "user_joined"


def test_leave():
    assert classify_member_event(True, False, ChatMember.LEFT) == "user_left"


def test_ban():
    assert classify_member_event(True, False, ChatMember.BANNED) == "user_banned"


def test_no_membership_change():
    assert classify_member_event(True, True, ChatMember.ADMINISTRATOR) is None
