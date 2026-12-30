import os
import time
from typing import Any
import requests

from buscar_juegos.buscarJuegos import GAMERPOWER_SITE_URL, Game
from buscar_juegos.seen import  save_seen


WEBHOOK_URL = os.environ.get("DISCORD_WEBHOOK_URL", "").strip()

BATCH_SIZE = 10  # Máximo recomendado (Discord permite hasta 25 fields por embed)


def _truncate(text: str, limit: int) -> str:
    if len(text) <= limit:
        return text
    return text[: limit - 1].rstrip() + "…"


def _post_with_retry(payload: dict[str, Any], max_retries: int = 4) -> None:
    for attempt in range(max_retries + 1):
        try:
            resp = requests.post(WEBHOOK_URL, json=payload, timeout=15)
        except requests.RequestException:
            if attempt < max_retries:
                time.sleep(min(2**attempt, 16))
                continue
            raise

        if resp.status_code == 429 or resp.status_code >= 500:
            if attempt < max_retries:
                retry_after = resp.headers.get("Retry-After")
                try:
                    delay = float(retry_after) if retry_after else float(2**attempt)
                except ValueError:
                    delay = float(2**attempt)
                time.sleep(min(delay, 30))
                continue
        resp.raise_for_status()
        return


def send_discord_batches(games: list[Game], seen: set[str]) -> int:
    if not WEBHOOK_URL:
        raise RuntimeError("Falta DISCORD_WEBHOOK_URL en el entorno.")

    total = len(games)
    sent_count = 0

    for start in range(0, total, BATCH_SIZE):
        batch = games[start : start + BATCH_SIZE]
        batch_num = (start // BATCH_SIZE) + 1
        total_batches = (total + BATCH_SIZE - 1) // BATCH_SIZE

        fields: list[dict[str, str | bool]] = []
        for offset, g in enumerate(batch, 1):
            idx = start + offset
            field_name = _truncate(f"{idx}. [{g['title']}]({g['url']})", 256)
            field_value = _truncate(f"{g['info']}\n* {g['source']}", 1024)
            fields.append({"name": field_name, "value": field_value, "inline": False})

        payload: dict[str, Any] = {}
        if batch_num == 1:
            payload["content"] = f"Juegos gratis ({GAMERPOWER_SITE_URL})"
        payload["embeds"] = [
            {
                "title": _truncate(
                    f"🎁 Juegos Gratis Disponibles (lote {batch_num}/{total_batches})",
                    256,
                ),
                "description": f"Mostrando {len(batch)} de {total} novedades:",
                "color": 3447003,
                "fields": fields,
                "footer": {"text": f"GamerPower • {total} regalos nuevos"},
            }
        ]

        _post_with_retry(payload)

        # Persiste solo los IDs del lote ya confirmado por Discord
        seen.update(str(g["item_id"]) for g in batch)
        save_seen(seen)
        sent_count += len(batch)

        if batch_num < total_batches:
            time.sleep(0.8)

    return sent_count