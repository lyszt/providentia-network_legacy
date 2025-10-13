import multiprocessing
import os
from multiprocessing import Process
import django
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "providentia.settings")


def run_django():
    from django.core.management import execute_from_command_line
    execute_from_command_line(["manage.py", "runserver", "--noreload"])

def run_telegram():
    if __name__ == "__main__" or os.environ.get("RUN_MAIN") == "true":
        from django.core.management import call_command
        django.setup()
        call_command("run_bot")

def run_discord():
    if __name__ == "__main__" or os.environ.get("RUN_MAIN") == "true":
        from django.core.management import call_command
        django.setup()
        call_command("run_discord")

if __name__ == "__main__":
    p1 = Process(target=run_django)
    p1.start()

    p2 = Process(target=run_telegram)
    p2.start()

    p3 = Process(target=run_discord)
    p3.start()

    p1.join()
    p2.join()
    p3.join()