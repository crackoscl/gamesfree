
from buscar_juegos.seen import load_seen
from buscar_juegos.buscarJuegos import fetch_gamerpower_free_games
from buscar_juegos.send_discord import send_discord_batches


def main() -> None:
    seen = load_seen()
    games = fetch_gamerpower_free_games()
    nuevos = [g for g in games if str(g["item_id"]) not in seen]
    if not nuevos:
        print("Sin novedades.")
        return

    sent = send_discord_batches(nuevos, seen)
    print(f"Enviados {sent} juegos nuevos a Discord.")


if __name__ == "__main__":
    main()