import json
import os
import requests
from buscarJuegos import GAMERPOWER_SITE_URL, fetch_gamerpower_free_games

WEBHOOK_URL = os.environ.get("DISCORD_WEBHOOK_URL", "").strip()
SEEN_FILE = "seen.json"


def load_seen() -> set[str]:
    if not os.path.exists(SEEN_FILE):
        return set()
    with open(SEEN_FILE, "r", encoding="utf-8") as f:
        content = f.read().strip()
        if not content:
            return set()
        data = json.loads(content)
        return set(str(x) for x in data) if isinstance(data, list) else set()

def save_seen(seen: set[str]) -> None:
    with open(SEEN_FILE, "w", encoding="utf-8") as f:
        json.dump(sorted(seen), f, ensure_ascii=False, indent=2)


def send_discord_webhook(games: list[dict]) -> None:
    if not WEBHOOK_URL:
        raise RuntimeError("Falta DISCORD_WEBHOOK_URL en el entorno.")
    
    # Agrupamos todos los juegos en un único embed con fields
    fields = [
        {
            "name": f"{idx}. [{g['title']}]({g['url']})",
            "value": f"{g['info']}\n* {g['source']}",
            "inline": False
        }
        for idx, g in enumerate(games, 1)
    ]
    
    payload = {
        "content": f"Juegos gratis ({GAMERPOWER_SITE_URL})",
        "embeds": [
            {
                "title": "🎁 Juegos Gratis Disponibles (GamerPower)",
                "description": f"Se encontraron {len(games)} juegos gratuitos temporales:",
                "color": 3447003,  # Color azul Discord
                "fields": fields,
                "footer": {"text": f"GamerPower • {len(games)} regalos en total"}
            }
        ],
    }
    resp = requests.post(WEBHOOK_URL, json=payload, timeout=15)
    resp.raise_for_status()


def main() -> None:
    seen = load_seen()
    games = fetch_gamerpower_free_games()
    nuevos = [g for g in games if str(g["item_id"]) not in seen]
    if not nuevos:
        print("Sin novedades.")
        return

    send_discord_webhook(nuevos)
    seen.update(str(g["item_id"]) for g in nuevos)
    save_seen(seen)
    print(f"Enviados {len(nuevos)} juegos nuevos a Discord.")


if __name__ == "__main__":
    main()