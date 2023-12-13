from telegram import error
from modules.constants import *
import logging
import requests
import os
import json

logging.basicConfig(filename=os.path.join(root_path, 'data', 'log.txt'), level=logging.INFO, format="%(levelname)s:%(asctime)s:%(message)s")
logger = logging.getLogger()
console = logging.StreamHandler()
console.setLevel(logging.INFO)
formatter = logging.Formatter("%(levelname)s:%(asctime)s:%(message)s")
console.setFormatter(formatter)
logging.getLogger().addHandler(console)


def get_api_username(username):
    payload = {'api_key': myToken, 'username': username}
    response = requests.get(APIurl, params=payload)
    if response.json()['result']['id']:
        return response.json()['result']['id']
    else:
        return False


def get_user_id(username):
    try:
        chat = get_api_username(username)
    except (error.RetryAfter, KeyError) as e:
        logger.critical(f"Failed to get user_id of user {username} using API")
        return False
    return chat

def is_mod(update):
    """takes update, and checks if user sending the updates is in the allowed user list"""
    user = bot.get_chat_member(update.message['chat']['id'], update.message['from_user']['id'])
    if user.status in allowed_roles:
        return True
    return False


def is_superadmin(update):
    """takes update, and checks if user sending the updates is a super admin"""
    user = bot.get_chat_member(update.message['chat']['id'], update.message['from_user']['id'])
    if user.can_promote_members or user.status == "creator":
        return True
    return False


def is_allowed_user(update):
    """uses get_json_whitelist to get whitelist and checks if user id in it, returns bool"""
    # allowed_users = json.loads(get_json_whitelist())['ids']
    # if update.message['from_user']['id'] in allowed_users:
    #     return True
    # return False
    return root_users