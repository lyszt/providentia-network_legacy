from django.apps import AppConfig


class BackgroundConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'background'

    def ready(self):
        # Start the cloned Discord bot (Providentia) when Django starts in the reloader child process.
        import os
        if os.environ.get("RUN_MAIN") != "true":
            return

        try:
            import importlib.util
            from pathlib import Path
            import threading
            import discord
            import sys

            bot_path = Path(__file__).resolve().parent / "management" / "commands" / "Clairemont" / "Bot" / "Modules" / "ProvidentiaBot.py"
            if not bot_path.exists():
                print(f"Providentia bot file not found at {bot_path}")
                return

            bot_package_parent = str(bot_path.parent.parent.parent)
            if bot_package_parent not in sys.path:
                sys.path.insert(0, bot_package_parent)

            spec = importlib.util.spec_from_file_location("clairemont.ClairemontBot", str(bot_path))
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)

            intents = discord.Intents.default()
            intents.message_content = True

            bot_directory = str(bot_path.parent.parent.parent)  # points to the Bot/ directory's parent (Clairemont)
            ShadowBot = getattr(module, "ShadowBot", None)
            if ShadowBot is None:
                print("ShadowBot class not found in ProvidentiaBot.py")
                return

            bot_instance = ShadowBot(intents, directory=bot_directory)

            # Start the bot in a background daemon thread so Django can continue serving
            def _start_bot():
                try:
                    bot_instance.start_in_thread()
                except Exception as e:
                    print("Error starting Providentia bot:", e)

            t = threading.Thread(target=_start_bot, name="start-providentia-bot", daemon=True)
            t.start()

            print("Provisioning: started Providentia Discord bot in background thread.")
        except Exception as e:
            print("Failed to provision Providentia bot on startup:", e)
