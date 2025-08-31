import os
import json
import time
import asyncio
import threading
from functools import wraps

import telebot
from django.core.management.base import BaseCommand

from Data.models import TelegramMessages
from Modules.Executioner.discord import DiscordAgent
from Modules.Executioner.weather import Weather
from Modules.Security.verify import Verification
from Modules.Language.response import Language
from google import genai
from google.genai import types

TELEGRAM_TOKEN = os.getenv("TELEGRAM_TOKEN")
GEMINI_TOKEN = os.getenv("GEMINI_TOKEN")
USER_CONFIG = "Config/preferences.json"

# Initialize Gemini client
gemini_client = genai.Client(api_key=GEMINI_TOKEN)

_background_loop = None
def get_background_loop():
    global _background_loop
    if _background_loop is None:
        _background_loop = asyncio.new_event_loop()
        threading.Thread(target=_background_loop.run_forever, daemon=True).start()
    return _background_loop

class Command(BaseCommand):
    help = "Run the long-lived Telegram bot"

    def handle(self, *args, **options):
        bot = telebot.TeleBot(TELEGRAM_TOKEN)
        self.stdout.write(self.style.SUCCESS(f"Running telegram bot at ID: {bot.bot_id}"))

        # Load user preferences
        with open(USER_CONFIG) as f:
            preferred_language = json.load(f).get('preferred_language', 'en')

        # Decorator for verified users
        def verified_handler(**registration_kwargs):
            def decorator(handler):
                @wraps(handler)
                def wrapper(message):
                    if not Verification().verify_telegram(message.from_user.id):
                        return bot.reply_to(message, "Forgive me, but I can't respond to you.")
                    return handler(message)
                bot.register_message_handler(wrapper, **registration_kwargs)
                return wrapper
            return decorator

        # Standard commands
        @bot.message_handler(commands=['start', 'hello', 'help'])
        def send_welcome(message):
            bot.reply_to(message, f"Greetings. I am Providentia Magnata. Commands available: "
                                  f"['start','help','hello','weather','clima','note','reminder']")

        # Verified commands
        @verified_handler(commands=['note', 'reminder'])
        def set_note(message):
            bot.reply_to(message, "Command in development.")

        @verified_handler(commands=['send'])
        def send(message):
            args = message.text.split(' ')
            if len(args) < 4:
                bot.reply_to(message, "Provide a valid argument. FORMAT: /send [APP] [CHAT ID] [MESSAGE]")
                return
            if args[1].lower() == 'discord' and args[2].isnumeric():
                chat_id = args[2]
                sentence = " ".join(args[3:])
                try:
                    # Schedule Discord send coroutine
                    asyncio.run_coroutine_threadsafe(
                        DiscordAgent(gemini_client=gemini_client).send_message(input=sentence, chat_id=chat_id),
                        get_background_loop()
                    )
                except Exception as e:
                    bot.reply_to(message, f"Error: {str(e)}")
            else:
                bot.reply_to(message, "Provide a valid argument. FORMAT: /send [APP] [CHAT ID] [MESSAGE]")

        @verified_handler(commands=['weather','clima'])
        def send_weather(message):
            weather = asyncio.run(Weather().get())
            response = asyncio.run(Language(gemini_client).generate_from_prompt(f"""
                Based on the city of Chapecó, explain this weather: {weather}.
                Describe it plainly in paragraphs.
            """))
            bot.reply_to(message, response)

        # Record and respond to all messages
        @verified_handler(func=lambda msg: True)
        def interpret(message):
            previous_messages = TelegramMessages.select().where(
                TelegramMessages.user_id == int(message.from_user.id)
            ).order_by(TelegramMessages.created_at.desc()).limit(20)
            previous_messages = [f"USER: {sentence.content} at {sentence.created_at}" for sentence in previous_messages]

            response = asyncio.run(Language(gemini_client).generate_simple_response([
                preferred_language,
                f"Previous messages: {previous_messages} - USER MESSAGE: {message.text}"
            ]))

            TelegramMessages.create(user_id=message.from_user.id, content=f"USER: {message.text} PROVIDENTIA: {response}")
            bot.reply_to(message, response)

        bot.infinity_polling()
