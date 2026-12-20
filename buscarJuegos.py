import requests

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


def resolve_claim_url(url: str) -> str:
    try:
        response = requests.get(
            url,
            headers=BROWSER_HEADERS,
            allow_redirects=True,
            stream=True,
            timeout=15,
        )
    except requests.RequestException:
        return url
    try:
        return response.url if response.history else url
    finally:
        response.close()


def fetch_gamerpower_free_games(debug: bool = False) -> list[dict]:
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

    giveaways = response.json()
    if not isinstance(giveaways, list):
        raise ValueError("GamerPower devolvió una respuesta JSON inesperada")

    games: list[dict] = []
    for giveaway in giveaways:
        if not isinstance(giveaway, dict):
            raise ValueError("GamerPower devolvió un regalo con formato inesperado")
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

        source_url = giveaway.get("gamerpower_url") or GAMERPOWER_SITE_URL
        game_url = resolve_claim_url(claim_url)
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