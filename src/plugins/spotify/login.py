"""Autoriza Zodi con Spotify una sola vez y guarda el token en .cache.

Uso (desde la raíz del proyecto):

    .venv\\Scripts\\python.exe -m src.plugins.spotify.login

El navegador se abrirá para que inicies sesión y aceptes los permisos. El token
queda guardado y Zodi lo renueva automáticamente a partir de ahí.
"""

import os
import sys

from dotenv import load_dotenv

from src.plugins.spotify.plugin import (
    DEFAULT_CACHE_PATH,
    REQUIRED_SCOPES,
    SPOTIPY_AVAILABLE,
)


def main() -> int:
    load_dotenv()

    if not SPOTIPY_AVAILABLE:
        print(
            "ERROR: falta la librería spotipy. Instálala con:\n"
            "  .venv\\Scripts\\pip.exe install spotipy"
        )
        return 1

    from spotipy.cache_handler import CacheFileHandler
    from spotipy.oauth2 import SpotifyOAuth

    client_id = (os.getenv("SPOTIFY_CLIENT_ID") or "").strip()
    client_secret = (os.getenv("SPOTIFY_CLIENT_SECRET") or "").strip()
    redirect_uri = (
        os.getenv("SPOTIFY_REDIRECT_URI") or "http://localhost:8888/callback"
    ).strip()
    cache_path = (os.getenv("SPOTIFY_CACHE_PATH") or DEFAULT_CACHE_PATH).strip()

    if not client_id or not client_secret:
        print(
            "ERROR: faltan SPOTIFY_CLIENT_ID y/o SPOTIFY_CLIENT_SECRET en .env.\n"
            "Cópialos de https://developer.spotify.com/dashboard y vuelve a intentarlo."
        )
        return 1

    print("Spotify Developer Dashboard -> Redirect URI (debe coincidir EXACTAMENTE):")
    print(f"  {redirect_uri}")
    print()
    print(f"Scopes solicitados: {REQUIRED_SCOPES}")
    print(f"Token que se guardará en: {cache_path}")
    print()

    try:
        input("Pulsa Enter para abrir el navegador y autorizar Spotify...")
    except EOFError:
        print("No hay una consola interactiva. Ejecuta este comando desde una terminal.")
        return 1

    auth_manager = SpotifyOAuth(
        client_id=client_id,
        client_secret=client_secret,
        redirect_uri=redirect_uri,
        scope=REQUIRED_SCOPES,
        cache_handler=CacheFileHandler(cache_path=cache_path),
        open_browser=True,
        show_dialog=True,
    )

    try:
        # as_dict=False evita el aviso de deprecación de spotipy; el token se
        # guarda en el cache igualmente.
        token = auth_manager.get_access_token(as_dict=False, check_cache=False)
    except Exception as e:
        print(f"ERROR durante la autorización: {e}")
        print()
        print("Comprueba que el Redirect URI del Dashboard es exactamente:")
        print(f"  {redirect_uri}")
        return 1

    if not token:
        print("ERROR: Spotify no devolvió ningún token.")
        return 1

    print()
    print("Autorización completada. Zodi ya puede controlar Spotify.")
    print(f"Token guardado en: {cache_path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
