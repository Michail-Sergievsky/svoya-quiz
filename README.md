# Svoyak Online

## Deploy on Render

Create a Python 3 Web Service from the GitHub repository. Use the repository root and the branch containing `Svoya.py`.

| Setting | Value |
| --- | --- |
| Build command | `pip install -r requirements.txt` |
| Start command | `python Svoya.py` |
| Instances | 1 |
| Health check path | `/` |

Set these environment variables in the Render dashboard before starting the service.

| Variable | Value |
| --- | --- |
| `PYTHON_VERSION` | `3.14.10` (tested runtime) |
| `HOST_PASSWORD` | A new private password for the host |
| `SECRET_KEY` | A separate random value generated with Render’s Generate button or `python -c "import secrets; print(secrets.token_hex(32))"` |

Keep both secrets out of Git. Startup requires both values. For local use, export them in the shell before running the start command.

Render supplies `PORT`. Flask-SocketIO runs Eventlet on `0.0.0.0` using that port, with a local default of `5000`. All players share one in-memory game. Restarting or redeploying the service resets it.
