# Plugin `spotify`

**Archivo:** `src/plugins/spotify/plugin.py`  
**Clase:** `SpotifyPlugin`  
**Categoría:** música

## Qué hace

Controla la reproducción de Spotify mediante la **Spotify Web API** con
`spotipy`: reproducir una canción o un artista, pausar, reanudar, pasar de
pista, subir/bajar el volumen y consultar qué está sonando.

## Configuración

| Variable | Obligatoria | Descripción |
|---|---|---|
| `SPOTIFY_CLIENT_ID` | Sí | Client ID de la app de Spotify |
| `SPOTIFY_CLIENT_SECRET` | Sí | Client Secret |
| `SPOTIFY_REDIRECT_URI` | No | Por defecto `http://localhost:8888/callback` |
| `SPOTIFY_CACHE_PATH` | No | Ruta del token OAuth; por defecto `.cache` en la raíz del proyecto |

La `SPOTIFY_REDIRECT_URI` debe coincidir **exactamente** con la que está dada de
alta en el [Spotify Developer Dashboard](https://developer.spotify.com/dashboard)
de la app (esquema, host, puerto y ruta). El script de autorización imprime el
valor que está usando para que puedas compararlo.

### Scopes solicitados

```
user-read-playback-state
user-modify-playback-state
user-read-currently-playing
```

### Autorización (una sola vez)

El plugin no abre el navegador ni pide datos por consola desde Zodi: si no hay
token, devuelve un mensaje claro. La autorización se hace una vez desde una
terminal, en la raíz del proyecto:

```powershell
.venv\Scripts\python.exe -m src.plugins.spotify.login
```

El comando abre el navegador, pide iniciar sesión y aceptar los permisos, y
guarda el token en `.cache` (o en `SPOTIFY_CACHE_PATH`). A partir de ahí
`spotipy` renueva el token automáticamente; no hay que repetir el proceso salvo
que se revoque el acceso o se cambien los scopes.

`.cache` está incluido en `.gitignore`.

### Inicialización

```python
auth_manager = SpotifyOAuth(
    client_id=...,
    client_secret=...,
    redirect_uri=...,
    scope=REQUIRED_SCOPES,
    cache_handler=CacheFileHandler(cache_path=...),
    open_browser=False,
)
self.sp = spotipy.Spotify(auth_manager=auth_manager)
```

Si falta `spotipy`, faltan las credenciales o no hay token, el plugin queda
desactivado de forma controlada y todas las herramientas devuelven un mensaje
legible en vez de lanzar una excepción.

## Dispositivos

La Web API no crea un reproductor por sí sola: hace falta un dispositivo abierto
(app de escritorio, móvil o web). Antes de cada orden de reproducción el plugin:

1. Consulta `sp.devices()`.
2. Usa el dispositivo activo si existe.
3. Si no hay ninguno activo pero sí disponibles, transfiere la reproducción al
   primero con `sp.transfer_playback()`.
4. Si no hay ningún dispositivo, devuelve:
   «No hay ningún dispositivo de Spotify disponible. Abre la app de Spotify…»

También traduce el error `404 NO_ACTIVE_DEVICE` de spotipy a ese mismo mensaje.

## Herramientas

La clave de `get_executors()` es el nombre que recibe Gemini.

### `spotify_play`

```python
play_music(query: str = "") -> str
```

- **Sin `query`:** reanuda la reproducción actual.
- **Con `query`:** busca canciones y artistas. Si el texto coincide exactamente
  con el nombre de un artista, reproduce el contexto del artista (sus temas más
  populares). Si no, reproduce la primera canción encontrada.

Respuestas de ejemplo:

```
Reproduciendo 'Bohemian Rhapsody' de Queen en Spotify.
Reproduciendo lo más escuchado de Queen en Spotify.
No encontré canciones ni artistas para 'X' en Spotify.
```

### `spotify_pause`

Pausa la reproducción. Si no hay nada sonando, lo indica.

### `spotify_resume`

Reanuda la reproducción pausada.

### `spotify_next`

Pasa a la siguiente canción.

### `spotify_previous`

Vuelve a la canción anterior.

### `spotify_current`

Consulta la canción actual e indica título, artista, estado
(`Sonando` / `En pausa`) y dispositivo.

### `spotify_volume_up` / `spotify_volume_down`

Suben o bajan el volumen un 10 %, limitado al rango 0–100 %.

### `spotify_set_volume`

```python
set_volume(level: int) -> str
```

Fija el volumen en un porcentaje concreto (0–100).

## Manejo de errores

Todas las funciones capturan las excepciones de `spotipy` y devuelven texto
legible para que Zodi lo pueda decir:

| Situación | Resultado |
|---|---|
| Sin credenciales | «Spotify no está configurado: faltan SPOTIFY_CLIENT_ID…» |
| Sin token | Instrucción para ejecutar `python -m src.plugins.spotify.login` |
| Sin dispositivo | «No hay ningún dispositivo de Spotify disponible…» |
| `404 NO_ACTIVE_DEVICE` | Se traduce al mensaje anterior |
| `401` | Aviso de sesión caducada y cómo volver a autorizar |
| `403` | Aviso de cuenta Premium/permisos |
| `429` | Aviso de límite temporal de peticiones |
| Sin conexión | «No se pudo conectar con Spotify…» |

## Comprobación aislada

```powershell
# Diagnóstico real (credenciales, token, dispositivos, canción actual)
.venv\Scripts\python.exe scripts\spotify_check.py

# Pruebas con un cliente falso, sin credenciales ni red
.venv\Scripts\python.exe scripts\spotify_check.py --self-test

# Probar una reproducción real
.venv\Scripts\python.exe scripts\spotify_check.py --play "Bohemian Rhapsody"
```

## Requisitos prácticos

- Cuenta de Spotify.
- App creada en el Spotify Developer Dashboard con el redirect URI exacto.
- Un dispositivo abierto y con sesión iniciada.
- Cuenta **Premium** para controlar la reproducción (limitación de Spotify).

## Limitaciones

- No crea un reproductor si no hay ninguno abierto.
- La búsqueda reproduce el artista si el texto coincide exactamente con su
  nombre; en caso contrario, reproduce la primera canción encontrada.
- No gestiona playlists ni la biblioteca del usuario.
- Las llamadas a la Web API son síncronas, igual que en el resto de plugins.
