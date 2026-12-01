# Unknown Bot

A small Python Discord bot prototype that connects to the Discord Gateway and creates text channels in a configured server.

## Status

In Development

The current implementation waits for the `READY` event and then creates the configured channels through the Discord REST API. Gateway heartbeat acknowledgement, session resume, and reconnect handling are not fully implemented, so this should be treated as an experimental prototype rather than a production-ready bot.

## Requirements

- Python 3.10+
- A Discord application/bot with permission to manage channels in the target server

## Setup

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
```

Add the bot token, target server ID, and comma-separated channel names to `.env`.

## Run

```powershell
py main.py
```

Keep `.env` private. Never commit a real bot token.

