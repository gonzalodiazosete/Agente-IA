# 02 · Estructura del proyecto

## Árbol de directorios

```
Zodi/
├── .env                          # Secretos y rutas reales (no versionado)
├── .env.example                  # Plantilla de variables de entorno
├── .gitignore                    # Excluye .venv, cachés, .env y memoria local
├── AGENT.md                      # Notas de arquitectura para desarrollo
├── launch.bat                    # Lanzador de Windows con el Python del venv
├── main.py                       # Punto de entrada y composición de la app
├── requirements.txt              # Dependencias de Python
│
├── config/
│   ├── settings.json             # Configuración general (histórica)
│   └── google_token.json         # (Opcional) token OAuth de Google, no versionado
│
├── data/
│   ├── .gitkeep                  # Mantiene la carpeta en el repositorio
│   └── memory.json               # Memoria persistente del usuario (no versionada)
│
├── src/
│   ├── __init__.py               # Metadatos del paquete
│   │
│   ├── core/
│   │   ├── __init__.py
│   │   ├── gemini_live.py        # Cliente de Gemini Live API
│   │   ├── memory_manager.py     # Memoria persistente y prompt de sistema
│   │   ├── plugin_base.py        # Interfaz abstracta de plugins
│   │   └── plugin_manager.py     # Registro, exposición y ejecución de herramientas
│   │
│   ├── audio/
│   │   ├── __init__.py
│   │   ├── capture.py            # Micrófono → PCM 16 kHz
│   │   └── playback.py           # PCM 24 kHz → altavoces
│   │
│   ├── plugins/
│   │   ├── __init__.py
│   │   ├── pc_control/plugin.py
│   │   ├── obsidian/plugin.py
│   │   ├── weather/plugin.py
│   │   ├── memory/plugin.py
│   │   ├── spotify/plugin.py
│   │   ├── google_workspace/plugin.py
│   │   ├── mobile/plugin.py
│   │   └── vision/plugin.py
│   │
│   └── ui/
│       ├── __init__.py
│       ├── main_window.py        # Ventana principal y adjuntos
│       ├── settings_dialog.py    # Diálogo de ajustes
│       ├── system_tray.py        # Icono y menú de la bandeja
│       └── styles.qss            # Hoja de estilos oscura
│
└── docs/                         # Esta documentación
```

> **Nota sobre el árbol:** el repositorio contiene además dos archivos
> `* copy.py` (`src/core/gemini_live copy.py` y `src/audio/playback copy.py`).
> Son copias antiguas de trabajo, no se importan en ningún punto y no forman
> parte del flujo real. Se detallan en
> [13 · Notas y limitaciones](13-notas-y-limitaciones.md).

## Responsabilidad de cada archivo

### Raíz

| Archivo | Responsabilidad |
|---|---|
| `main.py` | Carga `.env`, instancia memoria, plugins, audio y cliente Gemini, crea la ventana, aplica QSS y arranca el bucle qasync |
| `requirements.txt` | Dependencias mínimas con versiones mínimas |
| `.env.example` | Plantilla de claves: Gemini, clima, Spotify, Obsidian |
| `launch.bat` | `cd` al proyecto y ejecuta `main.py` con `.venv\Scripts\python.exe` |
| `AGENT.md` | Resumen de arquitectura y módulos para desarrolladores |
| `config/settings.json` | Configuración prevista de nombre, voz, audio y plugins (el código actual no la lee) |
| `data/memory.json` | Estado persistente del usuario: perfil, tareas, notas, entrenos y ajustes |

### `src/core/`

| Archivo | Responsabilidad |
|---|---|
| `gemini_live.py` | Abre la sesión Live, envía audio/texto/imágenes, recibe audio y texto, gestiona *tool calls*, VAD, barge-in y estados |
| `memory_manager.py` | Lee y escribe `memory.json`, expone operaciones de memoria y construye el *system instruction* |
| `plugin_base.py` | Clase abstracta que define el contrato de todos los plugins |
| `plugin_manager.py` | Guarda plugins, activa/desactiva, recolecta ejecutores y despacha llamadas del modelo |

### `src/audio/`

| Archivo | Responsabilidad |
|---|---|
| `capture.py` | `sounddevice.InputStream` a 16 kHz, mono, int16; callback hacia Gemini; mute |
| `playback.py` | `sounddevice.RawOutputStream` a 24 kHz, mono, int16; cola FIFO, buffer y corte inmediato |

### `src/plugins/`

Cada subcarpeta contiene un `plugin.py` con una clase que hereda de
`PluginBase`. No hay `__init__.py` por plugin: se importan por ruta completa
(`src.plugins.<nombre>.plugin`).

| Plugin | Responsabilidad |
|---|---|
| `pc_control` | Acciones sobre Windows: apps, URLs, búsquedas, volumen, PowerShell |
| `obsidian` | Notas Markdown dentro de un vault |
| `weather` | Clima actual vía OpenWeatherMap o wttr.in |
| `memory` | Operaciones sobre la memoria persistente |
| `spotify` | Control de reproducción con Spotify Web API |
| `google_workspace` | Gmail y Google Calendar |
| `mobile` | Notificaciones ntfy, webhook Tasker y ADB |
| `vision` | Compresión de imágenes y análisis de la última imagen |

### `src/ui/`

| Archivo | Responsabilidad |
|---|---|
| `main_window.py` | Composición de la UI, chat, micrófono, adjuntos, portapapeles, ajustes y cierre a bandeja |
| `settings_dialog.py` | Nombre del asistente, voz y ruta del vault |
| `system_tray.py` | Icono generado por código, menú Mostrar/Pausar/Salir y notificaciones |
| `styles.qss` | Tema oscuro: fondos, botones, campos, estados y grupos |

## Dónde vive el estado

| Estado | Ubicación | ¿Persiste? |
|---|---|---|
| Perfil, tareas, notas, entrenos | `data/memory.json` | Sí |
| Nombre del asistente y voz | `data/memory.json` → `system_settings` | Sí |
| Claves y rutas | `.env` | Sí, en disco |
| Ruta de Obsidian cambiada en Ajustes | `os.environ` del proceso | Solo hasta cerrar |
| Token OAuth de Google | `config/google_token.json` | Sí, si existe |
| Caché de Spotify | Archivo por defecto de `spotipy` (`.cache`) | Sí |
| Conversación en curso | Memoria de la sesión Live | No |
| Última imagen analizada | Memoria del `VisionPlugin` | No |
| Historial del chat | Widget `QTextEdit` | No |

## Qué se versiona y qué no

`.gitignore` excluye:

- `.venv/`
- `__pycache__/` y `*.pyc`
- `.env`
- `data/memory.json`
- `data/memory.local.json`
- `.vscode/` y `.idea/`

Esto significa que la memoria del usuario y los secretos **no** se suben al
repositorio. `config/google_token.json` no está en `.gitignore`, así que conviene
mantenerlo fuera de commits manualmente.

## Cómo se relacionan las capas

```
main.py
  ├── crea MemoryManager ─────────────► data/memory.json
  ├── crea PluginManager
  │     └── registra 8 plugins ────────► src/plugins/*
  ├── crea AudioCapture / AudioPlayback
  ├── crea GeminiLiveClient
  │     ├── usa MemoryManager (prompt + voz)
  │     ├── usa PluginManager (herramientas)
  │     └── usa AudioPlayback (voz de salida)
  └── crea MainWindow
        ├── usa GeminiLiveClient (callbacks y envío)
        ├── usa AudioCapture (mute)
        ├── usa PluginManager (visión)
        └── usa SettingsDialog / SystemTrayManager
```

La dependencia siempre apunta hacia el núcleo: los plugins conocen
`PluginBase` y, como mucho, `MemoryManager`; el núcleo no conoce la UI. La UI es
la única capa que conoce a todas las demás.

Continúa en [03 · Arquitectura y flujo](03-arquitectura-y-flujo.md).
