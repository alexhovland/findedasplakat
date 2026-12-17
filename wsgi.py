"""Entry point for WSGI hosts like PythonAnywhere. Settings come from the .env file next to this one."""

import os
from pathlib import Path

from app.server import create_app
from app.settings import load_settings, read_env_file

HERE = Path(__file__).resolve().parent

env = {**read_env_file(HERE / ".env"), **os.environ}
# The host starts the app from another folder, so a relative DATA_DIR must point next to the code.
env["DATA_DIR"] = str(HERE / env.get("DATA_DIR", "data"))
application = create_app(load_settings(env))
