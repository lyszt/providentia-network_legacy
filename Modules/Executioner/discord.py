import asyncio
import hashlib
import importlib
import logging
import os
import re
import sys
from concurrent.futures import ThreadPoolExecutor
import datetime

import requests
import pyperclip
import feedparser
import pyautogui
import keyboard
import threading
from bs4 import BeautifulSoup
from pathlib import Path
from google import genai
from google.genai import types
from .audio import Speak

GEMINI_TOKEN = os.getenv('GEMINI_TOKEN')
import discord

class SecurityError(Exception):
    pass

class DiscordAgent:
    def __init__(self, gemini_client: genai.Client):
        self.gemini_client = gemini_client
        self.intents = discord.Intents.default()
        self.intents.message_content = True
        self.intents.guilds = True
        self.intents.reactions = True
        self.intents.members = True
        self.discord_client = discord.Client(intents=self.intents)

    async def execute_order(self, interaction, request: str, client):
        def setCommand(prompt: str) -> dict:
            try:
                print(f"Generating command for prompt: {prompt}")

                system_prompt = f"""GENERATE PYTHON CODE FOR DISCORD BOT, REACTING TO USER INSIDE
                FUNCTION:
        Input: {prompt}
        RULES:
        0. Don't query or do anything with message.content. NEVER repeat what the user said
        1. ONLY generate code inside the function: async def execute(message, client, console):
        2. NO markdown, comments, or text formatting
        3. 4-space indentation EXACTLY. Put FOUR SPACES everytime you indent.
        4. Strings should be in the language of the prompt
        5. Strict discord.py syntax
        6. You are strictly prohibited to make if statements
        7. Import all used libraries, if any. 
        8. If doing ssh connections using asyncssh, use known_hosts=None
        ======================================
        EXAMPLE OUTPUT:
        async def execute(message, client, console):
            await interaction.response.send_message("Greetings.")
        """

                response = self.gemini_client.models.generate_content(
                    model="gemini-2.0-flash-thinking-exp-01-21",
                    config={'thinking_config': {'include_thoughts': True}},
                    contents=system_prompt,
                )

                clean_code = re.sub(r'```.*?```|#.*|"interaction"|`', '', response.text).strip()
                clean_code = clean_code.replace("python","", 1)
                process = {
                    'command_code': clean_code,
                    'thoughts': [part for part in response.candidates[0].content.parts if part.thought]
                }
                return process
            except Exception as e:
                print(f"Command generation error: {str(e)}")
                code = '''async def execute(message, client, console):
    await interaction.response.send_message("Systems critical - engineer required.")'''
                return {'command_code': code, 'thoughts': []}

        def buildCommand(command_code: str):
            try:
                os.makedirs("temp", exist_ok=True)
                file_path = os.path.join("temp", "command.py")
                with open(file_path, "w", encoding='UTF-8') as f:
                    f.write(command_code)

                spec = importlib.util.spec_from_file_location("temp.command", file_path)
                command_module = importlib.util.module_from_spec(spec)
                spec.loader.exec_module(command_module)
                return command_module
            except Exception as e:
                print(f"Command build failed: {e}")
                return None

        async def execute_module(interaction, client, module):
            if module and hasattr(module, 'execute'):
                try:
                    await module.execute(interaction, client, print)
                except Exception as err:
                    await interaction.channel.send(f"Detected error: {err}")

        def build_audio(text):
            Speak().text_to_speech(text)
            Speak().play_audio("temp/speech.mp3")

        # Main command handler
        result = setCommand(request)
        module = buildCommand(result['command_code'])

        if result['thoughts']:
            for thought in result['thoughts']:
                print(f"Thought: {thought}")
                with ThreadPoolExecutor() as pool:
                    await asyncio.get_event_loop().run_in_executor(pool, build_audio, thought)
        else:
            with ThreadPoolExecutor() as pool:
                thought = await asyncio.get_event_loop().run_in_executor(
                    pool,
                    lambda: self.gemini_client.models.generate_content(
                        model="gemini-2-5-flash",
                        contents=f"You are a voice assistant. In first person, summarize the actions you performed in {result['command_code']}. Speak in past tense. Be respectful, serious, and call me sir."
                    )
                )
            print(f"Thought: {thought.text}")
            with ThreadPoolExecutor() as pool:
                await asyncio.gather(
                    execute_module(interaction, client, module),
                    asyncio.get_event_loop().run_in_executor(pool, build_audio, thought.text)
                )

    async def send_message(self, input, chat_id):
        DISCORD_TOKEN = os.getenv('DISCORD_TOKEN')
        if not DISCORD_TOKEN:
            print("DISCORD_TOKEN not found. Make sure the .env file is in the right location.")
            return

        @self.discord_client.event
        async def on_ready():
            print(f"Providence initialized at {datetime.datetime.now()}")
            channel = self.discord_client.get_channel(int(chat_id))
            if channel:
                await channel.send(input)
            else:
                print(f"Channel with ID {chat_id} not found.")

        await self.discord_client.start(DISCORD_TOKEN)
