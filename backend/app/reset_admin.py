"""Forget the admin password:  docker compose exec web python -m app.reset_admin

Restart the web service afterwards to get a new setup code.
"""

from .auth import reset_admin
from .db import init_db

if __name__ == "__main__":
    init_db()
    reset_admin()
    print("Admin password cleared. Restart SkyCode and use the new setup code from the log.")
