import os
import json
import asyncio
import threading
from functools import wraps
import requests

import telebot
from django.core.management.base import BaseCommand

from Data.models import TelegramMessages, db
from Modules.Security.verify import Verification

TELEGRAM_TOKEN = os.getenv("TELEGRAM_TOKEN")
API_BASE = os.getenv("BOT_API_BASE", "http://127.0.0.1:8000/api")

_background_loop = None

def get_background_loop():
    global _background_loop
    if _background_loop is None:
        _background_loop = asyncio.new_event_loop()
        threading.Thread(target=_background_loop.run_forever, daemon=True).start()
    return _background_loop

class Command(BaseCommand):
    help = "Run the long-lived Telegram bot (API-backed)"

    def handle(self, *args, **options):
        self.stdout.write(self.style.WARNING("[run_bot] Starting Telegram bot (API-backed) ..."))

        if not TELEGRAM_TOKEN:
            self.stderr.write(self.style.ERROR("[run_bot] TELEGRAM_TOKEN not set. Aborting."))
            return

        # Ensure peewee tables exist
        try:
            if db.is_closed():
                db.connect(reuse_if_open=True)
            db.create_tables([TelegramMessages])
        except Exception as e:
            self.stderr.write(self.style.ERROR(f"[run_bot] DB init failed: {e}"))

        try:
            bot = telebot.TeleBot(TELEGRAM_TOKEN)
        except Exception as e:
            self.stderr.write(self.style.ERROR(f"[run_bot] TeleBot init failed: {e}"))
            return

        # Utility to call central API
        def call_api(command: str, payload: dict | None = None, user_id=None):
            url = f"{API_BASE}/command"
            body = {
                'command': command,
                'payload': payload or {},
                'platform': 'telegram',
                'user_id': user_id,
            }
            try:
                resp = requests.post(url, json=body, timeout=25)
                if resp.status_code == 200:
                    return resp.json()
                return {'error': f"status_{resp.status_code}", 'detail': resp.text[:300]}
            except Exception as e:
                return {'error': 'unreachable', 'detail': str(e)}

        # Decorator for verified users
        def verified_handler(**registration_kwargs):
            def decorator(handler):
                @wraps(handler)
                def wrapper(message):
                    try:
                        if not Verification().verify_telegram(message.from_user.id):
                            return bot.reply_to(message, "Access denied.")
                        return handler(message)
                    except Exception as inner_e:
                        bot.reply_to(message, f"Internal error: {inner_e}")
                bot.register_message_handler(wrapper, **registration_kwargs)
                return wrapper
            return decorator

        @bot.message_handler(commands=['start','help','hello'])
        def start_help(message):
            bot.reply_to(message, "API-backed Providentia online. Commands: /weather /clima /note /reminder /send /ping")

        @verified_handler(commands=['ping'])
        def ping(message):
            bot.reply_to(message, "pong")

        @verified_handler(commands=['weather','clima'])
        def weather(message):
            result = call_api('weather', user_id=message.from_user.id)
            if result.get('error'):
                bot.reply_to(message, f"Error: {result.get('error')} - {result.get('detail','')}")
            else:
                bot.reply_to(message, result.get('response') or str(result))

        @verified_handler(commands=['send'])
        def send(message):
            parts = message.text.split(' ', 3)
            if len(parts) < 4:
                bot.reply_to(message, "FORMAT: /send discord <CHAT_ID> <MESSAGE>")
                return
            _, app, chat_id, content = parts
            if app.lower() != 'discord' or not chat_id.isnumeric():
                bot.reply_to(message, "Only discord supported: /send discord <CHAT_ID> <MESSAGE>")
                return
            result = call_api('send_discord', payload={'chat_id': chat_id, 'text': content}, user_id=message.from_user.id)
            if result.get('error'):
                bot.reply_to(message, f"Dispatch failed: {result['error']} {result.get('detail','')}")
            else:
                bot.reply_to(message, "Message queued for Discord.")

        @verified_handler(commands=['note','reminder'])
        def note(message):
            result = call_api('note', user_id=message.from_user.id)
            bot.reply_to(message, result.get('message','No response'))

        # Catch-all conversational handler
        @verified_handler(func=lambda m: True)
        def interpret(message):
            context = f"USER_MESSAGE: {message.text}"
            result = call_api('simple_response', payload={'context': context, 'lang': 'en'}, user_id=message.from_user.id)
            response_text = result.get('response') or f"Error: {result.get('error')}"
            try:
                TelegramMessages.create(user_id=message.from_user.id, content=f"USER: {message.text} PROVIDENTIA: {response_text}")
            except Exception:
                pass
            bot.reply_to(message, response_text)

        self.stdout.write(self.style.SUCCESS("[run_bot] Entering polling (API-backed)."))
        try:
            bot.infinity_polling()
        except KeyboardInterrupt:
            self.stdout.write(self.style.WARNING("[run_bot] Interrupted."))
        except Exception as e:
            self.stderr.write(self.style.ERROR(f"[run_bot] Polling crashed: {e}"))
