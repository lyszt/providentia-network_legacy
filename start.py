import multiprocessing
import os
from multiprocessing import Process
import django
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "providentia.settings")


def run_django():
    from django.core.management import execute_from_command_line
    print("[start.py] Launching Django development server...")
    execute_from_command_line(["manage.py", "runserver", "--noreload"])


def run_telegram():
    try:
        print("[start.py] Initializing Telegram bot process...")
        django.setup()
        from django.core.management import call_command
        call_command("run_bot")
    except Exception as e:
        print(f"[start.py] Telegram bot failed to start: {e}")


def run_discord():
    try:
        print("[start.py] Initializing Discord bot process via management command...")
        django.setup()
        from django.core.management import call_command
        call_command("run_discord")
    except Exception as e:
        print(f"[start.py] Discord bot failed to start: {e}")


if __name__ == "__main__":

    p1 = Process(target=run_django, name="django-server")
    p2 = Process(target=run_telegram, name="telegram-bot")
    p3 = Process(target=run_discord, name="discord-bot")

    p1.start()
    p2.start()
    p3.start()

    print("[start.py] Started processes:")
    print(f" - Django PID: {p1.pid}")
    print(f" - Telegram PID: {p2.pid}")
    print(f" - Discord PID: {p3.pid}")

    try:
        p1.join()
        p2.join()
        p3.join()
    except KeyboardInterrupt:
        print("[start.py] KeyboardInterrupt received. Terminating child processes...")
        for p in (p1, p2, p3):
            if p.is_alive():
                p.terminate()
        for p in (p1, p2, p3):
            p.join(timeout=5)
        print("[start.py] Shutdown complete.")
