from django.core.management.base import BaseCommand
import os
import sys
import importlib.util
from pathlib import Path
import discord

class Command(BaseCommand):
    help = "Run the Providentia (ShadowBot) Discord bot from ProvidentiaBot.py"

    def add_arguments(self, parser):
        parser.add_argument('--thread', action='store_true', help='Start bot in background thread (returns control).')

    def handle(self, *args, **options):
        token = os.getenv("DISCORD_TOKEN")
        if not token:
            self.stderr.write(self.style.ERROR("[run_discord] DISCORD_TOKEN not set in environment. Aborting."))
            return

        # Locate ProvidentiaBot.py relative to this command file
        bot_path = Path(__file__).resolve().parent / "Clairemont" / "Bot" / "Modules" / "ProvidentiaBot.py"
        if not bot_path.exists():
            self.stderr.write(self.style.ERROR(f"[run_discord] ProvidentiaBot.py not found at {bot_path}"))
            return

        # Ensure parent (Clairemont) is importable for relative imports inside the bot package
        clairemont_root = str(bot_path.parent.parent.parent)  # .../Clairemont
        if clairemont_root not in sys.path:
            sys.path.insert(0, clairemont_root)

        try:
            spec = importlib.util.spec_from_file_location("clairemont.ProvidentiaBot", str(bot_path))
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)
        except Exception as e:
            self.stderr.write(self.style.ERROR(f"[run_discord] Failed to load ProvidentiaBot module: {e}"))
            return

        ShadowBot = getattr(module, 'ShadowBot', None)
        if ShadowBot is None:
            self.stderr.write(self.style.ERROR("[run_discord] ShadowBot class not found in ProvidentiaBot.py"))
            return

        intents = discord.Intents.default()
        intents.message_content = True
        intents.guilds = True
        intents.members = True
        intents.reactions = True

        try:
            bot_instance = ShadowBot(intents, directory=clairemont_root)
        except Exception as e:
            self.stderr.write(self.style.ERROR(f"[run_discord] Failed to instantiate ShadowBot: {e}"))
            return

        use_thread = options.get('thread')
        if use_thread:
            self.stdout.write(self.style.WARNING("[run_discord] Starting Providentia (ShadowBot) in background thread..."))
            try:
                bot_instance.start_in_thread()
                self.stdout.write(self.style.SUCCESS("[run_discord] ShadowBot thread started. Press CTRL+C to exit command shell."))
                # Keep process alive so thread isn't killed immediately
                import time
                while True:
                    time.sleep(3600)
            except KeyboardInterrupt:
                self.stdout.write(self.style.WARNING("[run_discord] Shutdown requested (KeyboardInterrupt)."))
            except Exception as e:
                self.stderr.write(self.style.ERROR(f"[run_discord] ShadowBot thread crashed: {e}"))
        else:
            self.stdout.write(self.style.WARNING("[run_discord] Running Providentia (ShadowBot) synchronously (blocking)..."))
            try:
                bot_instance.run()
            except KeyboardInterrupt:
                self.stdout.write(self.style.WARNING("[run_discord] Shutdown requested (KeyboardInterrupt)."))
            except Exception as e:
                self.stderr.write(self.style.ERROR(f"[run_discord] ShadowBot crashed: {e}"))
