"""Comprobación aislada del plugin de Spotify.

Uso (desde la raíz del proyecto):

    .venv\\Scripts\\python.exe scripts\\spotify_check.py
    .venv\\Scripts\\python.exe scripts\\spotify_check.py --play "Bohemian Rhapsody"
    .venv\\Scripts\\python.exe scripts\\spotify_check.py --self-test

`--self-test` usa un cliente falso: no necesita credenciales ni red.
"""

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from dotenv import load_dotenv

load_dotenv(ROOT / ".env")

from src.plugins.spotify.plugin import SpotifyPlugin  # noqa: E402


class FakeSpotify:
    """Cliente mínimo que imita los métodos de spotipy usados por el plugin."""

    def __init__(self, devices=None, current=None, search_result=None):
        self._devices = [dict(d) for d in (devices or [])]
        self._current = current
        self._search_result = search_result or {}
        self.calls = []
        self.transferred = None

    def devices(self):
        return {"devices": self._devices}

    def transfer_playback(self, device_id=None, force_play=False):
        self.transferred = device_id
        for device in self._devices:
            device["is_active"] = device.get("id") == device_id
        self.calls.append(("transfer_playback", device_id, force_play))

    def current_playback(self):
        return self._current

    def search(self, q=None, limit=10, type=None):
        self.calls.append(("search", q, limit, type))
        return self._search_result

    def start_playback(self, device_id=None, uris=None, context_uri=None):
        self.calls.append(("start_playback", device_id, uris, context_uri))

    def pause_playback(self, device_id=None):
        self.calls.append(("pause_playback", device_id))

    def next_track(self, device_id=None):
        self.calls.append(("next_track", device_id))

    def previous_track(self, device_id=None):
        self.calls.append(("previous_track", device_id))

    def volume(self, volume_percent, device_id=None):
        self.calls.append(("volume", volume_percent, device_id))
        if self._current and self._current.get("device"):
            self._current["device"]["volume_percent"] = volume_percent


def make_plugin(sp):
    """Crea un SpotifyPlugin sin ejecutar __init__ (sin red ni credenciales)."""
    plugin = SpotifyPlugin.__new__(SpotifyPlugin)
    plugin.client_id = "test"
    plugin.client_secret = "test"
    plugin.redirect_uri = "http://localhost:8888/callback"
    plugin.cache_path = str(ROOT / ".cache")
    plugin.sp = sp
    plugin._auth_manager = None
    plugin._needs_auth = False
    plugin._config_error = None
    plugin._auth_error = None
    return plugin


def check(name, condition, detail=""):
    if condition:
        print(f"OK   {name}")
        return True
    print(f"FAIL {name}" + (f" -> {detail}" if detail else ""))
    return False


def run_self_test() -> int:
    from spotipy.exceptions import SpotifyException

    ok = True
    device = {
        "id": "dev1",
        "name": "PC",
        "type": "Computer",
        "is_active": False,
        "is_restricted": False,
        "volume_percent": 50,
    }
    track_result = {
        "tracks": {
            "items": [
                {
                    "uri": "spotify:track:1",
                    "name": "Bohemian Rhapsody",
                    "artists": [{"name": "Queen"}],
                }
            ]
        },
        "artists": {"items": []},
    }

    # 1. Sin dispositivos disponibles.
    sp = FakeSpotify(devices=[])
    plugin = make_plugin(sp)
    message = plugin.play_music("Queen")
    ok &= check(
        "sin dispositivos devuelve un mensaje claro",
        "No hay ningún dispositivo" in message,
        message,
    )
    ok &= check(
        "sin dispositivos no intenta buscar",
        not any(call[0] == "search" for call in sp.calls),
    )

    # 2. Dispositivo abierto pero inactivo: se transfiere y se reproduce.
    sp = FakeSpotify(devices=[dict(device)], search_result=track_result)
    plugin = make_plugin(sp)
    message = plugin.play_music("Bohemian Rhapsody")
    started = any(
        call[0] == "start_playback"
        and call[1] == "dev1"
        and call[2] == ["spotify:track:1"]
        for call in sp.calls
    )
    ok &= check("usa el primer dispositivo disponible", sp.transferred == "dev1", sp.calls)
    ok &= check("reproduce la canción encontrada", started, sp.calls)
    ok &= check(
        "el mensaje incluye canción y artista",
        "Bohemian Rhapsody" in message and "Queen" in message,
        message,
    )

    # 3. Nombre de artista exacto: reproduce el contexto del artista.
    sp = FakeSpotify(
        devices=[{**device, "is_active": True}],
        search_result={
            "tracks": {"items": []},
            "artists": {"items": [{"uri": "spotify:artist:queen", "name": "Queen"}]},
        },
    )
    plugin = make_plugin(sp)
    message = plugin.play_music("Queen")
    ok &= check(
        "reproduce un artista por su contexto",
        any(
            call[0] == "start_playback" and call[3] == "spotify:artist:queen"
            for call in sp.calls
        ),
        sp.calls,
    )
    ok &= check("mensaje de artista legible", "Queen" in message, message)

    # 4. Sin resultados de búsqueda.
    sp = FakeSpotify(
        devices=[{**device, "is_active": True}],
        search_result={"tracks": {"items": []}, "artists": {"items": []}},
    )
    plugin = make_plugin(sp)
    message = plugin.play_music("zzzzzz")
    ok &= check("avisa cuando no hay resultados", "No encontré" in message, message)

    # 5. spotipy lanza 404 NO_ACTIVE_DEVICE.
    sp = FakeSpotify(devices=[{**device, "is_active": True}])

    def raise_no_device(device_id=None):
        raise SpotifyException(
            404, -1, "Player command failed: No active device found", "NO_ACTIVE_DEVICE"
        )

    sp.next_track = raise_no_device  # type: ignore[method-assign]
    plugin = make_plugin(sp)
    message = plugin.next_track()
    ok &= check(
        "traduce el error NO_ACTIVE_DEVICE",
        "No hay ningún dispositivo" in message,
        message,
    )

    # 6. Canción actual.
    sp = FakeSpotify(
        current={
            "is_playing": True,
            "device": {"name": "PC", "volume_percent": 40, "id": "dev1"},
            "item": {"name": "Song", "artists": [{"name": "Artist"}]},
        }
    )
    plugin = make_plugin(sp)
    message = plugin.get_current_track()
    ok &= check(
        "describe la canción actual",
        "Sonando" in message and "Song" in message and "Artist" in message,
        message,
    )

    # 7. Volumen con límites.
    sp = FakeSpotify(
        current={
            "is_playing": True,
            "device": {"name": "PC", "volume_percent": 95, "id": "dev1"},
            "item": {"name": "Song", "artists": [{"name": "Artist"}]},
        }
    )
    plugin = make_plugin(sp)
    message = plugin.volume_up()
    ok &= check(
        "sube el volumen y lo limita a 100",
        "100%" in message and ("volume", 100, "dev1") in sp.calls,
        f"{message} | {sp.calls}",
    )

    sp = FakeSpotify(
        current={
            "is_playing": True,
            "device": {"name": "PC", "volume_percent": 3, "id": "dev1"},
            "item": {"name": "Song", "artists": [{"name": "Artist"}]},
        }
    )
    plugin = make_plugin(sp)
    message = plugin.volume_down()
    ok &= check(
        "baja el volumen y lo limita a 0",
        "0%" in message and ("volume", 0, "dev1") in sp.calls,
        f"{message} | {sp.calls}",
    )

    # 8. Pausa sin nada reproduciéndose.
    sp = FakeSpotify(current=None)
    plugin = make_plugin(sp)
    message = plugin.pause_music()
    ok &= check("pausa sin reproducción avisa", "No hay ninguna canción" in message, message)

    # 9. Las funciones se pueden convertir en herramientas de Gemini.
    from google.genai import types

    try:
        for executor in plugin.get_executors().values():
            types.FunctionDeclaration.from_callable_with_api_option(callable=executor)
        ok &= check("las herramientas generan un esquema válido para Gemini", True)
    except Exception as e:
        ok &= check("las herramientas generan un esquema válido para Gemini", False, str(e))

    # 10. El PluginManager debe exponer las claves de get_executors() como
    # nombres de herramienta, no los nombres de los métodos Python.
    from src.core.plugin_manager import PluginManager

    manager = PluginManager()
    manager.register_plugin(plugin)
    tools = manager.get_gemini_tools()
    declared = {
        declaration.name
        for tool in tools
        for declaration in (tool.function_declarations or [])
    }
    expected = set(plugin.get_executors())
    ok &= check(
        "PluginManager expone las claves de get_executors()",
        declared == expected,
        f"{declared} != {expected}",
    )
    ok &= check("Gemini recibe spotify_play", "spotify_play" in declared, declared)

    import asyncio

    result = asyncio.run(manager.execute_tool_call("spotify_pause", {}))
    ok &= check(
        "execute_tool_call encuentra spotify_pause",
        "no encontrada" not in str(result),
        str(result),
    )

    # 11. Si el token desaparece, el plugin debe avisar en vez de llamar a
    # spotipy, que abriría un input() bloqueante en plena conversación.
    sp = FakeSpotify(devices=[{**device, "is_active": True}])

    class EmptyCacheHandler:
        def get_cached_token(self):
            return None

    class FakeAuthManager:
        cache_handler = EmptyCacheHandler()

    plugin = make_plugin(sp)
    plugin._auth_manager = FakeAuthManager()
    message = plugin.play_music("Queen")
    ok &= check(
        "sin token avisa y no bloquea pidiendo input()",
        "autorizada" in message and not any(call[0] == "search" for call in sp.calls),
        f"{message} | {sp.calls}",
    )

    return 0 if ok else 1


def run_real_check(play_query=None) -> int:
    plugin = SpotifyPlugin()
    print(f"Client ID configurado:     {'sí' if plugin.client_id else 'NO'}")
    print(f"Client Secret configurado: {'sí' if plugin.client_secret else 'NO'}")
    print(f"Redirect URI:              {plugin.redirect_uri}")
    print(f"Archivo de token:          {plugin.cache_path}")
    print(f"Token existe:              {Path(plugin.cache_path).exists()}")
    print(f"Estado:                    {plugin.status()}")
    print(f"Canción actual:            {plugin.get_current_track()}")
    if play_query:
        print(f"Reproducir '{play_query}':  {plugin.play_music(play_query)}")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Comprueba el plugin de Spotify de Zodi.")
    parser.add_argument(
        "--self-test",
        action="store_true",
        help="Ejecuta pruebas con un cliente falso (sin credenciales ni red).",
    )
    parser.add_argument(
        "--play",
        metavar="QUERY",
        help="Busca y reproduce una canción o artista (requiere autorización real).",
    )
    args = parser.parse_args()

    if args.self_test:
        return run_self_test()
    return run_real_check(args.play)


if __name__ == "__main__":
    sys.exit(main())
