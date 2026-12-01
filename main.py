"""
Discord Gateway (WebSocket) + REST: подключение бота и создание текстовых каналов.

Бот подключается к Gateway, ждёт READY, затем создаёт каналы через REST API.
"""

import asyncio
import json
import os
import sys

import aiohttp
import websockets
from dotenv import load_dotenv

API_BASE = "https://discord.com/api/v10"
GATEWAY_VERSION = 10


def load_config() -> tuple[str, str, list[str]]:
    load_dotenv()

    token = os.getenv("DISCORD_BOT_TOKEN")
    guild_id = os.getenv("GUILD_ID")
    raw_names = os.getenv("CHANNEL_NAMES", "")

    if not token:
        print("Ошибка: задайте DISCORD_BOT_TOKEN в .env")
        sys.exit(1)
    if not guild_id:
        print("Ошибка: задайте GUILD_ID в .env")
        sys.exit(1)

    names = [n.strip() for n in raw_names.split(",") if n.strip()]
    if not names:
        print("Ошибка: задайте CHANNEL_NAMES в .env (через запятую)")
        sys.exit(1)

    return token, guild_id, names


async def get_gateway_url(session: aiohttp.ClientSession) -> str:
    async with session.get(f"{API_BASE}/gateway") as resp:
        resp.raise_for_status()
        data = await resp.json()
        return f"{data['url']}/?v={GATEWAY_VERSION}&encoding=json"


async def create_text_channel(
    session: aiohttp.ClientSession,
    token: str,
    guild_id: str,
    name: str,
) -> dict:
    headers = {
        "Authorization": f"Bot {token}",
        "Content-Type": "application/json",
    }
    payload = {"name": name, "type": 0}

    async with session.post(
        f"{API_BASE}/guilds/{guild_id}/channels",
        headers=headers,
        json=payload,
    ) as resp:
        body = await resp.json()
        if resp.status not in (200, 201):
            raise RuntimeError(f"Не удалось создать «{name}»: {resp.status} {body}")
        return body


async def run_gateway_and_create_channels(
    token: str,
    guild_id: str,
    channel_names: list[str],
) -> None:
    ready_event = asyncio.Event()
    state = {"last_sequence": None}

    async with aiohttp.ClientSession() as http:
        gateway_url = await get_gateway_url(http)

        async with websockets.connect(gateway_url, max_size=16 * 1024 * 1024) as ws:
            heartbeat_task: asyncio.Task | None = None

            async def heartbeat_loop(interval_ms: int) -> None:
                while True:
                    await asyncio.sleep(interval_ms / 1000)
                    payload = {"op": 1, "d": state["last_sequence"]}
                    await ws.send(json.dumps(payload))

            async def create_channels_after_ready() -> None:
                await ready_event.wait()
                print(f"Создаём {len(channel_names)} канал(ов)...")
                for name in channel_names:
                    channel = await create_text_channel(http, token, guild_id, name)
                    print(f"  ✓ #{channel['name']} (id={channel['id']})")
                print("Готово.")

            creator_task = asyncio.create_task(create_channels_after_ready())

            async for raw in ws:
                msg = json.loads(raw)
                op = msg.get("op")
                event = msg.get("t")
                data = msg.get("d")
                seq = msg.get("s")

                if seq is not None:
                    state["last_sequence"] = seq

                if op == 10:
                    interval_ms = data["heartbeat_interval"]
                    if heartbeat_task:
                        heartbeat_task.cancel()
                    heartbeat_task = asyncio.create_task(heartbeat_loop(interval_ms))

                    identify = {
                        "op": 2,
                        "d": {
                            "token": token,
                            "intents": 0,
                            "properties": {
                                "os": "windows",
                                "browser": "sbot",
                                "device": "sbot",
                            },
                        },
                    }
                    await ws.send(json.dumps(identify))
                    print("Отправлен IDENTIFY, ожидаем READY...")

                elif op == 0 and event == "READY":
                    user = data["user"]
                    print(f"Подключено как {user['username']} (бот, id={user['id']})")
                    ready_event.set()

                elif op == 9:
                    creator_task.cancel()
                    raise RuntimeError("Сессия недействительна. Перезапустите скрипт.")

                elif op == 7:
                    print("Discord запросил reconnect — перезапустите скрипт.")
                    break

                if creator_task.done() and not creator_task.cancelled():
                    break

            await creator_task


def main() -> None:
    token, guild_id, channel_names = load_config()
    asyncio.run(run_gateway_and_create_channels(token, guild_id, channel_names))


if __name__ == "__main__":
    main()
