from concurrent.futures import ThreadPoolExecutor
import time
from typing import Any, TypedDict, cast
import requests


class Game(TypedDict):
    source: str
    item_id: str
    title: str
    url: str
    is_direct_url: bool
    source_url: str
    info: str
    instructions: object

GAMERPOWER_GIVEAWAYS_URL = "https://www.gamerpower.com/api/giveaways"
GAMERPOWER_SITE_URL = "https://www.gamerpower.com/"
GAMERPOWER_PLATFORM_ALIASES = {
    "Steam": {"steam"},
    "Epic Games Store": {"epic games store"},
    "GOG": {"gog"},
    "Humble Bundle": {"humble", "humble bundle"},
    "Prime Gaming": {"prime gaming", "amazon prime gaming"},
}
HEADERS = {"User-Agent": "AllStoresFreeDealsBot/1.0"}
BROWSER_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/131.0.0.0 Safari/537.36"
    )
}


def resolve_claim_url(url: str, max_retries: int = 2) -> str:
    for attempt in range(max_retries + 1):
        try:
            response = requests.get(
                url,
                headers=BROWSER_HEADERS,
                allow_redirects=True,
                stream=True,
                timeout=15,
            )
            try:
                if response.status_code == 429 or response.status_code >= 500:
                    if attempt < max_retries:
                        retry_after = response.headers.get("Retry-After")
                        delay = float(retry_after) if retry_after and retry_after.isdigit() else (attempt + 1)
                        time.sleep(min(delay, 10))
                        continue
                    return url
                return response.url if response.history else url
            finally:
                response.close()
        except requests.RequestException:
            if attempt < max_retries:
                time.sleep(attempt + 1)
                continue
            return url
    return url


def _resolve_urls_concurrently(urls: list[str], max_workers: int = 6) -> dict[str, str]:
    unique_urls = list(dict.fromkeys(urls))
    if not unique_urls:
        return {}
    workers = min(max_workers, len(unique_urls))
    with ThreadPoolExecutor(max_workers=workers) as executor:
        resolved = list(executor.map(resolve_claim_url, unique_urls))
    return dict(zip(unique_urls, resolved))


def fetch_gamerpower_free_games(debug: bool = False, max_workers: int = 6) -> list[Game]:
    response = requests.get(
        GAMERPOWER_GIVEAWAYS_URL,
        params={"type": "game"},
        headers=HEADERS,
        timeout=15,
    )
    if debug:
        print(f"[gamerpower] status={response.status_code}")
    if response.status_code == 201:
        return []
    response.raise_for_status()

    giveaways: Any = response.json()
    if not isinstance(giveaways, list):
        raise ValueError("GamerPower devolvió una respuesta JSON inesperada")

    pending: list[tuple[dict[str, Any], str, str, str, str]] = []
    for raw_giveaway in cast(list[object], giveaways):
        if not isinstance(raw_giveaway, dict):
            raise ValueError("GamerPower devolvió un regalo con formato inesperado")
        giveaway = cast(dict[str, Any], raw_giveaway)
        if str(giveaway.get("type", "")).casefold() != "game":
            continue

        platforms = {
            platform.strip().casefold()
            for platform in str(giveaway.get("platforms", "")).split(",")
        }
        store = next(
            (
                name
                for name, aliases in GAMERPOWER_PLATFORM_ALIASES.items()
                if platforms & aliases
            ),
            None,
        )
        if not store:
            continue

        title = str(giveaway.get("title") or "").strip()
        claim_url = giveaway.get("open_giveaway_url") or giveaway.get("open_giveaway")
        if (
            not title
            or not isinstance(claim_url, str)
            or not claim_url.startswith(("https://", "http://"))
        ):
            raise ValueError(
                f"Regalo de GamerPower sin título o enlace válido: {giveaway.get('id')}"
            )

        worth = str(giveaway.get("worth") or "").strip()
        end_date = str(giveaway.get("end_date") or "").strip()
        details = ["regalo temporal"]
        if worth and worth.casefold() != "n/a":
            details.append(f"valor {worth}")
        if end_date and end_date.casefold() != "n/a":
            details.append(f"hasta {end_date}")

        raw_source_url = giveaway.get("gamerpower_url")
        source_url = (
            raw_source_url
            if isinstance(raw_source_url, str) and raw_source_url
            else GAMERPOWER_SITE_URL
        )
        pending.append((giveaway, store, title, claim_url, source_url))

    resolved_map = _resolve_urls_concurrently(
        [item[3] for item in pending],
        max_workers=max_workers,
    )

    games: list[Game] = []
    for giveaway, store, title, claim_url, source_url in pending:
        worth = str(giveaway.get("worth") or "").strip()
        end_date = str(giveaway.get("end_date") or "").strip()
        details = ["regalo temporal"]
        if worth and worth.casefold() != "n/a":
            details.append(f"valor {worth}")
        if end_date and end_date.casefold() != "n/a":
            details.append(f"hasta {end_date}")

        game_url = resolved_map.get(claim_url, claim_url)
        games.append(
            {
                "source": f"GamerPower ({store})",
                "item_id": str(giveaway.get("id", source_url)),
                "title": title,
                "url": game_url,
                "is_direct_url": game_url != claim_url,
                "source_url": source_url,
                "info": ", ".join(details),
                "instructions": giveaway.get("instructions"),
            }
        )

    return games