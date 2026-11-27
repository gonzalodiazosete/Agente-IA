# 10 · Configuración

Zodi se configura mediante variables de entorno (`.env`) y, en menor medida,
mediante `config/settings.json` y la memoria persistente.

---

## Variables de entorno

Se cargan con `load_dotenv()` al principio de `main.py`, antes de importar los
plugins. Por eso los constructores de los plugins pueden leerlas directamente.

| Variable | Obligatoria | Usada por | Descripción |
|---|---|---|---|
| `GEMINI_API_KEY` | **Sí** | `GeminiLiveClient`, `VisionPlugin` | Clave de la API de Gemini |
| `VISION_MODEL` | No | `VisionPlugin` | Modelo de análisis; por defecto `gemini-3.1-flash-lite` |
| `OPENWEATHER_API_KEY` | No | `WeatherPlugin` | Clave de OpenWeatherMap; sin ella usa wttr.in |
| `SPOTIFY_CLIENT_ID` | Para Spotify | `SpotifyPlugin` | Client ID de la app |
| `SPOTIFY_CLIENT_SECRET` | Para Spotify | `SpotifyPlugin` | Client Secret |
| `SPOTIFY_REDIRECT_URI` | No | `SpotifyPlugin` | Por defecto `http://localhost:8888/callback` |
| `SPOTIFY_CACHE_PATH` | No | `SpotifyPlugin` | Ruta del token OAuth; por defecto `.cache` |
| `OBSIDIAN_VAULT_PATH` | Para Obsidian | `ObsidianPlugin` | Ruta absoluta al vault |
| `MOBILE_NTFY_TOPIC` | No | `MobilePlugin` | Tópico ntfy; por defecto `zodi_gonzalo_alerts` |
| `TASKER_WEBHOOK_URL` | No | `MobilePlugin` | Webhook de Tasker |

> `MOBILE_NTFY_TOPIC` y `TASKER_WEBHOOK_URL` se leen en el código pero **no
> aparecen** en `.env.example`.

### Ejemplo de `.env`

```env
GEMINI_API_KEY=tu_clave_de_gemini

# Opcional
VISION_MODEL=gemini-3.1-flash-lite
OPENWEATHER_API_KEY=tu_clave_de_openweather

SPOTIFY_CLIENT_ID=tu_client_id
SPOTIFY_CLIENT_SECRET=tu_client_secret
SPOTIFY_REDIRECT_URI=http://localhost:8888/callback
# SPOTIFY_CACHE_PATH=.cache

OBSIDIAN_VAULT_PATH=C:\Users\gonza\Documents\ObsidianVault

MOBILE_NTFY_TOPIC=zodi_topico_personal
TASKER_WEBHOOK_URL=http://192.168.1.50:8080/tasker
```

### Precedencia y momento de lectura

- `GeminiLiveClient` acepta `api_key` por constructor; si no se pasa, usa
  `GEMINI_API_KEY`.
- `VisionPlugin` acepta `api_key` y `model_name`; si no, usa entorno.
- `WeatherPlugin`, `SpotifyPlugin`, `ObsidianPlugin` y `MobilePlugin` leen el
  entorno **al construirse**.
- Cambiar una variable en tiempo de ejecución no afecta a una instancia ya
  creada.

---

## `config/settings.json`

Contenido actual:

```json
{
  "assistant_name": "Jarvis",
  "voice_name": "Puck",
  "model": "gemini-3.8-live",
  "audio": {
    "sample_rate_in": 16000,
    "sample_rate_out": 24000,
    "channels": 1,
    "chunk_size": 1024
  },
  "active_plugins": [
    "pc_control",
    "obsidian",
    "weather"
  ]
}
```

### Estado real

**Ningún módulo lee este archivo.** Se puede comprobar buscando `settings.json`
en el código: no aparece.

| Campo | Dónde se define realmente |
|---|---|
| `assistant_name` | `data/memory.json` → `system_settings.assistant_name` |
| `voice_name` | `data/memory.json` → `system_settings.voice_name` |
| `model` | `main.py`, parámetro `model_name="gemini-3.8-live"` |
| `audio.*` | Valores por defecto de `AudioCapture` y `AudioPlayback` |
| `active_plugins` | Todos los plugins se registran en `main.py` |

Por tanto, editar `settings.json` **no tiene efecto**. Se mantiene como
documentación histórica de la configuración prevista.

---

## Configuración desde la interfaz

El diálogo de ajustes permite cambiar:

| Ajuste | Se guarda en | Efecto |
|---|---|---|
| Nombre del asistente | `memory.json` | Título de la ventana al aceptar; prompt al reconectar |
| Voz de Gemini | `memory.json` | Voz al reconectar |
| Ruta de Obsidian | `os.environ` | Solo tras reiniciar |

---

## Credenciales y archivos sensibles

| Archivo | Contenido | ¿Versionado? |
|---|---|---|
| `.env` | Claves de API y rutas | No (`.gitignore`) |
| `data/memory.json` | Datos personales | No (`.gitignore`) |
| `config/google_token.json` | Token OAuth de Google | **Sí, salvo que se excluya a mano** |
| `.cache` | Token de Spotify (creado por spotipy) | No (`.gitignore`) |

Recomendación: añadir `config/google_token.json` y `.cache` a `.gitignore`.

---

## Configuración del modelo y del audio

### Modelo de conversación

Fijado en `main.py`:

```python
gemini_client = GeminiLiveClient(
    ...,
    model_name="gemini-3.8-live"
)
```

Para cambiarlo hay que editar el código o modificar `main.py` para leerlo de una
variable de entorno o de `settings.json`.

### Audio

| Parámetro | Valor | Dónde |
|---|---|---|
| Entrada | 16 000 Hz, mono, int16 | `AudioCapture.__init__` |
| Bloque de entrada | 1024 frames | `AudioCapture.__init__` |
| Salida | 24 000 Hz, mono, int16 | `AudioPlayback.__init__` |
| Mute inicial | `True` | `AudioCapture.__init__` |

No hay variables de entorno para el audio. Los valores deben coincidir con lo
que espera Gemini Live: 16 kHz de entrada y 24 kHz de salida.

---

## Configuración de Obsidian

1. Copiar la ruta del vault en `.env`:

```env
OBSIDIAN_VAULT_PATH=C:\ruta\a\mi\vault
```

2. Reiniciar Zodi.
3. Verificar preguntando por una nota existente.

El prompt incluye un árbol de carpetas concreto; si el vault real no coincide,
el modelo podría crear notas en rutas que no existen (se crearán al vuelo) o
elegir una carpeta poco adecuada.

---

## Configuración de Google

1. Crear credenciales OAuth en Google Cloud Console.
2. Autorizar los scopes:
   - `gmail.readonly`
   - `calendar.events`
3. Guardar el token como `config/google_token.json`.
4. Reiniciar Zodi.

No hay flujo de autorización dentro de la app.

---

## Configuración de Spotify

1. Crear una app en el Spotify Developer Dashboard.
2. Añadir el redirect URI **exactamente** igual al de `.env`
   (`http://localhost:8888/callback` por defecto).
3. Copiar Client ID y Secret al `.env`.
4. Autorizar una sola vez desde una terminal:

   ```powershell
   .venv\Scripts\python.exe -m src.plugins.spotify.login
   ```

   El navegador se abre para iniciar sesión y aceptar los permisos. El token se
   guarda en `.cache` y spotipy lo renueva automáticamente.
5. Asegurarse de que hay un dispositivo abierto y cuenta Premium para controlar
   la reproducción.

Para comprobar el estado sin abrir Zodi:

```powershell
.venv\Scripts\python.exe scripts\spotify_check.py
```

---

## Configuración del móvil

### ntfy

1. Instalar la app ntfy en Android.
2. Suscribirse al tópico configurado (por defecto `zodi_gonzalo_alerts`).
3. Opcional: cambiar el tópico con `MOBILE_NTFY_TOPIC` y reiniciar.

### Tasker

Configurar un webhook que acepte un `POST` JSON con `title`, `message` y
`priority`, y poner la URL en `TASKER_WEBHOOK_URL`.

### ADB

Instalar las platform-tools de Android y asegurarse de que `adb` está en el
`PATH`. Conectar el móvil con depuración USB.

---

## Resumen de prioridades

```
¿Está en .env?          → se usa en la construcción del componente
¿Está en memory.json?  → se usa en el prompt / UI
¿Está en settings.json? → NO se usa en v1.0.0
¿Está hardcodeado?     → editar el código
```

Continúa en [11 · Instalación y ejecución](11-instalacion-y-ejecucion.md).
