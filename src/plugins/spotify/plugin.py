import os
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple

from src.core.plugin_base import PluginBase

try:
    from dotenv import load_dotenv

    # main.py ya carga el .env, pero el plugin también debe funcionar aislado
    # (por ejemplo, desde scripts/spotify_check.py).
    load_dotenv()
except Exception:
    pass

try:
    import spotipy
    from spotipy.cache_handler import CacheFileHandler
    from spotipy.exceptions import SpotifyException, SpotifyOauthError
    from spotipy.oauth2 import SpotifyOAuth

    SPOTIPY_AVAILABLE = True
except ImportError:
    SPOTIPY_AVAILABLE = False
    SpotifyException = None  # type: ignore[assignment]
    SpotifyOauthError = None  # type: ignore[assignment]
    SpotifyOAuth = None  # type: ignore[assignment]
    CacheFileHandler = None  # type: ignore[assignment]

try:
    from requests.exceptions import RequestException
except ImportError:
    RequestException = None  # type: ignore[assignment]


PROJECT_ROOT = Path(__file__).resolve().parents[3]
DEFAULT_CACHE_PATH = str(PROJECT_ROOT / ".cache")

# Scopes mínimos para leer el estado, controlar la reproducción y consultar
# qué está sonando.
REQUIRED_SCOPES = (
    "user-read-playback-state "
    "user-modify-playback-state "
    "user-read-currently-playing"
)


class NoActiveDeviceError(RuntimeError):
    """No hay ningún dispositivo de Spotify al que enviar la orden."""


class SpotifyPlugin(PluginBase):
    """
    Plugin para controlar la reproducción de Spotify mediante Spotify Web API.

    Permite buscar y reproducir canciones o artistas, pausar, reanudar, cambiar
    de pista, ajustar el volumen y consultar qué está sonando.
    """

    def __init__(
        self,
        client_id: Optional[str] = None,
        client_secret: Optional[str] = None,
        redirect_uri: Optional[str] = None,
        cache_path: Optional[str] = None,
    ):
        self.client_id = (client_id or os.getenv("SPOTIFY_CLIENT_ID") or "").strip()
        self.client_secret = (client_secret or os.getenv("SPOTIFY_CLIENT_SECRET") or "").strip()
        self.redirect_uri = (
            redirect_uri
            or os.getenv("SPOTIFY_REDIRECT_URI")
            or "http://localhost:8888/callback"
        ).strip()
        self.cache_path = (cache_path or os.getenv("SPOTIFY_CACHE_PATH") or DEFAULT_CACHE_PATH).strip()

        self.sp: Optional[Any] = None
        self._auth_manager: Optional[Any] = None
        self._needs_auth = False
        self._config_error: Optional[str] = None
        self._auth_error: Optional[str] = None

        self._init_spotify()

    # ------------------------------------------------------------------
    # Inicialización y autenticación
    # ------------------------------------------------------------------

    def _init_spotify(self) -> bool:
        if not SPOTIPY_AVAILABLE:
            self._config_error = (
                "Falta la librería spotipy en el entorno. Instálala con: "
                ".venv\\Scripts\\pip.exe install spotipy"
            )
            return False

        if not self.client_id or not self.client_secret:
            self._config_error = (
                "Spotify no está configurado: faltan SPOTIFY_CLIENT_ID y/o "
                "SPOTIFY_CLIENT_SECRET en el archivo .env."
            )
            return False

        try:
            self._auth_manager = SpotifyOAuth(
                client_id=self.client_id,
                client_secret=self.client_secret,
                redirect_uri=self.redirect_uri,
                scope=REQUIRED_SCOPES,
                cache_handler=CacheFileHandler(cache_path=self.cache_path),
                # No abrir el navegador desde Zodi: la autorización inicial se
                # hace una sola vez con `python -m src.plugins.spotify.login`.
                open_browser=False,
            )
            self.sp = spotipy.Spotify(auth_manager=self._auth_manager)

            token_info = self._auth_manager.cache_handler.get_cached_token()
            if token_info is None:
                self._needs_auth = True
            else:
                saved_scopes = set((token_info.get("scope") or "").split())
                required_scopes = set(REQUIRED_SCOPES.split())
                if not required_scopes.issubset(saved_scopes):
                    self._needs_auth = True
            return True
        except Exception as e:
            self._auth_error = f"No se pudo inicializar la autenticación de Spotify: {e}"
            self.sp = None
            return False

    def _auth_help_message(self) -> str:
        return (
            "Spotify está configurado, pero la cuenta todavía no está autorizada "
            "o le faltan permisos. Ejecuta una vez "
            "'.venv\\Scripts\\python.exe -m src.plugins.spotify.login' "
            "desde la carpeta del proyecto y autoriza la app en el navegador."
        )

    def _ensure_ready(self) -> Optional[str]:
        """Devuelve un mensaje legible si el plugin no puede usarse, o None."""
        if self._config_error:
            return self._config_error
        if self._auth_error:
            return f"{self._auth_error} {self._auth_help_message()}"
        if self.sp is None:
            return self._auth_help_message()
        if self._needs_auth:
            return self._auth_help_message()

        # Si el archivo de token desaparece mientras Zodi está abierto, spotipy
        # intentaría pedir el código por consola (input()) y bloquearía el
        # asistente. Comprobarlo aquí permite devolver un mensaje claro.
        if self._auth_manager is not None:
            try:
                token_info = self._auth_manager.cache_handler.get_cached_token()
            except Exception:
                token_info = None
            if token_info is None:
                self._needs_auth = True
                return self._auth_help_message()
        return None

    # ------------------------------------------------------------------
    # Dispositivos y errores
    # ------------------------------------------------------------------

    def _no_device_message(self) -> str:
        return (
            "No hay ningún dispositivo de Spotify disponible. Abre la app de "
            "Spotify en el ordenador o en el móvil, inicia sesión y vuelve a intentarlo."
        )

    def _list_devices(self) -> List[Dict[str, Any]]:
        response = self.sp.devices() or {}
        return list(response.get("devices") or [])

    def _ensure_active_device(self) -> str:
        """
        Devuelve el id del dispositivo activo. Si no hay ninguno activo pero sí
        dispositivos disponibles, transfiere la reproducción al primero.
        """
        devices = self._list_devices()
        if not devices:
            raise NoActiveDeviceError(self._no_device_message())

        active = next(
            (d for d in devices if d.get("is_active") and d.get("id")),
            None,
        )
        if active:
            return active["id"]

        candidates = [
            d for d in devices if d.get("id") and not d.get("is_restricted")
        ]
        if not candidates:
            candidates = [d for d in devices if d.get("id")]
        if not candidates:
            raise NoActiveDeviceError(self._no_device_message())

        device = candidates[0]
        try:
            # Premium permite activar un dispositivo que está abierto pero inactivo.
            self.sp.transfer_playback(device_id=device["id"], force_play=False)
        except Exception:
            # Algunos dispositivos rechazan la transferencia pero aceptan que se
            # les pase el device_id explícitamente al reproducir.
            pass
        return device["id"]

    def _format_error(self, error: Exception) -> str:
        """Convierte una excepción de spotipy en texto que Zodi pueda decir."""
        if isinstance(error, NoActiveDeviceError):
            return str(error)

        if SPOTIPY_AVAILABLE and isinstance(error, SpotifyException):
            status = getattr(error, "http_status", None)
            message = getattr(error, "msg", None) or str(error)
            reason = getattr(error, "reason", None) or ""
            combined = f"{message} {reason}".lower()

            if status == 404 and (
                "no active device" in combined or "no_active_device" in combined
            ):
                return self._no_device_message()
            if status == 401:
                self._needs_auth = True
                return (
                    "La sesión de Spotify ha caducado o no es válida. "
                    "Vuelve a ejecutar '.venv\\Scripts\\python.exe -m "
                    "src.plugins.spotify.login'."
                )
            if status == 403:
                return (
                    "Spotify ha rechazado la orden. Comprueba que tu cuenta es "
                    "Premium y que la app tiene permisos para controlar la reproducción."
                )
            if status == 429:
                return (
                    "Spotify ha limitado temporalmente las peticiones. "
                    "Inténtalo dentro de unos segundos."
                )
            if status == 404:
                return f"Spotify no encontró lo que se pedía: {message}"
            return f"Spotify devolvió un error ({status}): {message}"

        if SPOTIPY_AVAILABLE and isinstance(error, SpotifyOauthError):
            self._needs_auth = True
            return (
                "Spotify necesita autorización. Ejecuta una vez "
                "'.venv\\Scripts\\python.exe -m src.plugins.spotify.login' "
                "y autoriza la app."
            )

        if RequestException is not None and isinstance(error, RequestException):
            return (
                "No se pudo conectar con Spotify. Comprueba tu conexión a internet "
                "e inténtalo de nuevo."
            )

        return f"Error de Spotify: {error}"

    # ------------------------------------------------------------------
    # Reproducción
    # ------------------------------------------------------------------

    def play_music(self, query: str = "") -> str:
        """
        Reproduce música en Spotify. Si se indica una canción o artista, lo busca
        y lo reproduce; si no se indica nada, reanuda la reproducción actual.

        Args:
            query: Canción o artista que se quiere reproducir. Déjalo vacío para
                reanudar lo que estuviera sonando.
        """
        not_ready = self._ensure_ready()
        if not_ready:
            return not_ready

        try:
            query = (query or "").strip()
            if not query:
                return self.resume_music()

            # Comprobar el dispositivo antes de buscar: si no hay ninguno,
            # Zodi debe decir eso en vez de "no encontré la canción".
            device_id = self._ensure_active_device()

            results = self.sp.search(q=query, limit=5, type="track,artist") or {}
            tracks = ((results.get("tracks") or {}).get("items") or [])
            artists = ((results.get("artists") or {}).get("items") or [])

            # Si el nombre coincide exactamente con un artista, reproducimos su
            # contexto (sus temas más populares) en lugar de una canción suelta.
            artist_match = next(
                (
                    a
                    for a in artists
                    if (a.get("name") or "").casefold() == query.casefold()
                ),
                None,
            )
            if artist_match:
                return self._play_artist(artist_match, device_id)

            if tracks:
                track = tracks[0]
                track_uri = track.get("uri")
                if not track_uri:
                    return f"No pude obtener la canción '{query}' de Spotify."
                track_name = track.get("name") or "canción desconocida"
                artist_name = self._artists_to_text(track.get("artists"))
                self.sp.start_playback(device_id=device_id, uris=[track_uri])
                return f"Reproduciendo '{track_name}' de {artist_name} en Spotify."

            if artists:
                return self._play_artist(artists[0], device_id)

            return f"No encontré canciones ni artistas para '{query}' en Spotify."
        except Exception as e:
            return self._format_error(e)

    def _play_artist(self, artist: Dict[str, Any], device_id: str) -> str:
        artist_uri = artist.get("uri")
        artist_name = artist.get("name") or "el artista"
        if not artist_uri:
            return f"No pude obtener el artista '{artist_name}' de Spotify."
        self.sp.start_playback(device_id=device_id, context_uri=artist_uri)
        return f"Reproduciendo lo más escuchado de {artist_name} en Spotify."

    def resume_music(self) -> str:
        """Reanuda la reproducción de Spotify si está en pausa."""
        not_ready = self._ensure_ready()
        if not_ready:
            return not_ready

        try:
            playback = self.sp.current_playback()
            if playback and playback.get("is_playing"):
                return "Spotify ya está reproduciendo música."
            device_id = self._ensure_active_device()
            self.sp.start_playback(device_id=device_id)
            return "Reproducción reanudada en Spotify."
        except Exception as e:
            return self._format_error(e)

    def pause_music(self) -> str:
        """Pausa la música en Spotify."""
        not_ready = self._ensure_ready()
        if not_ready:
            return not_ready

        try:
            playback = self.sp.current_playback()
            if not playback or not playback.get("item"):
                return "No hay ninguna canción reproduciéndose en Spotify."
            if not playback.get("is_playing"):
                return "Spotify ya está en pausa."
            device_id = self._ensure_active_device()
            self.sp.pause_playback(device_id=device_id)
            return "Música pausada en Spotify."
        except Exception as e:
            return self._format_error(e)

    def next_track(self) -> str:
        """Pasa a la siguiente canción en Spotify."""
        not_ready = self._ensure_ready()
        if not_ready:
            return not_ready

        try:
            device_id = self._ensure_active_device()
            self.sp.next_track(device_id=device_id)
            return "Saltando a la siguiente canción en Spotify."
        except Exception as e:
            return self._format_error(e)

    def previous_track(self) -> str:
        """Vuelve a la canción anterior en Spotify."""
        not_ready = self._ensure_ready()
        if not_ready:
            return not_ready

        try:
            device_id = self._ensure_active_device()
            self.sp.previous_track(device_id=device_id)
            return "Volviendo a la canción anterior en Spotify."
        except Exception as e:
            return self._format_error(e)

    def get_current_track(self) -> str:
        """Devuelve información de la canción que está sonando actualmente."""
        not_ready = self._ensure_ready()
        if not_ready:
            return not_ready

        try:
            current = self.sp.current_playback()
            if not current or not current.get("item"):
                return "No hay ninguna canción reproduciéndose en Spotify."

            item = current["item"]
            title = item.get("name") or "canción desconocida"
            artist = self._artists_to_text(item.get("artists"))
            state = "Sonando" if current.get("is_playing") else "En pausa"
            device = (current.get("device") or {}).get("name")
            where = f" en {device}" if device else ""
            return f"{state}: '{title}' de {artist}{where}."
        except Exception as e:
            return self._format_error(e)

    # ------------------------------------------------------------------
    # Volumen
    # ------------------------------------------------------------------

    def _current_volume_and_device(self) -> Tuple[int, str]:
        playback = self.sp.current_playback()
        if playback and playback.get("device"):
            device = playback["device"]
            if device.get("volume_percent") is not None and device.get("id"):
                return int(device["volume_percent"]), device["id"]

        device_id = self._ensure_active_device()
        devices = self._list_devices()
        device = next((d for d in devices if d.get("id") == device_id), None)
        volume = device.get("volume_percent") if device else None
        return (int(volume) if volume is not None else 50), device_id

    def _change_volume(self, delta: int) -> str:
        not_ready = self._ensure_ready()
        if not_ready:
            return not_ready

        try:
            current, device_id = self._current_volume_and_device()
            new_volume = max(0, min(100, current + delta))
            if new_volume == current:
                return f"El volumen de Spotify ya está al {current}%."
            self.sp.volume(new_volume, device_id=device_id)
            return f"Volumen de Spotify al {new_volume}%."
        except Exception as e:
            return self._format_error(e)

    def volume_up(self) -> str:
        """Sube el volumen de Spotify un 10 por ciento."""
        return self._change_volume(10)

    def volume_down(self) -> str:
        """Baja el volumen de Spotify un 10 por ciento."""
        return self._change_volume(-10)

    def set_volume(self, level: int) -> str:
        """
        Fija el volumen de Spotify en un porcentaje concreto.

        Args:
            level: Volumen deseado entre 0 y 100.
        """
        not_ready = self._ensure_ready()
        if not_ready:
            return not_ready

        try:
            level = int(level)
        except (TypeError, ValueError):
            return "El volumen debe ser un número entre 0 y 100."

        level = max(0, min(100, level))
        try:
            device_id = self._ensure_active_device()
            self.sp.volume(level, device_id=device_id)
            return f"Volumen de Spotify al {level}%."
        except Exception as e:
            return self._format_error(e)

    # ------------------------------------------------------------------
    # Utilidades
    # ------------------------------------------------------------------

    @staticmethod
    def _artists_to_text(artists: Optional[List[Dict[str, Any]]]) -> str:
        names = [a.get("name") for a in (artists or []) if a.get("name")]
        return ", ".join(names) if names else "artista desconocido"

    def status(self) -> str:
        """Devuelve un resumen legible del estado del plugin (para diagnóstico)."""
        if self._config_error:
            return self._config_error
        if self._auth_error:
            return self._auth_error
        if self._needs_auth:
            return self._auth_help_message()

        try:
            devices = self._list_devices()
        except Exception as e:
            return self._format_error(e)

        if not devices:
            return (
                "Spotify está autorizado, pero no hay ningún dispositivo disponible. "
                "Abre la app de Spotify e inicia sesión."
            )

        descriptions = []
        for device in devices:
            name = device.get("name") or "Dispositivo"
            kind = device.get("type") or "desconocido"
            marker = " (activo)" if device.get("is_active") else ""
            descriptions.append(f"{name} [{kind}]{marker}")
        return "Spotify listo. Dispositivos: " + ", ".join(descriptions) + "."

    @property
    def name(self) -> str:
        return "spotify"

    @property
    def description(self) -> str:
        return (
            "Controla Spotify: reproduce canciones o artistas, pausa, reanuda, "
            "cambia de pista, ajusta el volumen y dice qué está sonando."
        )

    def get_tools(self) -> List[Dict[str, Any]]:
        return []

    def get_executors(self) -> Dict[str, Callable[..., Any]]:
        return {
            "spotify_play": self.play_music,
            "spotify_pause": self.pause_music,
            "spotify_resume": self.resume_music,
            "spotify_next": self.next_track,
            "spotify_previous": self.previous_track,
            "spotify_current": self.get_current_track,
            "spotify_volume_up": self.volume_up,
            "spotify_volume_down": self.volume_down,
            "spotify_set_volume": self.set_volume,
        }
