# 08 · Plugins

Zodi incluye ocho plugins. Cada uno vive en su propia carpeta dentro de
`src/plugins/` y expone una o varias herramientas al modelo.

## Resumen

| Plugin | Categoría | Requisitos | Herramientas | Doc |
|---|---|---|---|---|
| `pc_control` | Sistema | Windows | 5 | [pc-control.md](pc-control.md) |
| `obsidian` | Notas | Vault local | 3 | [obsidian.md](obsidian.md) |
| `weather` | Internet | Opcional: OpenWeatherMap | 1 | [weather.md](weather.md) |
| `memory` | Datos | `MemoryManager` | 4 | [memory.md](memory.md) |
| `spotify` | Música | Cuenta Spotify + credenciales | 5 | [spotify.md](spotify.md) |
| `google_workspace` | Productividad | Token OAuth de Google | 3 | [google-workspace.md](google-workspace.md) |
| `mobile` | Móvil | App ntfy / Tasker / ADB | 3 | [mobile.md](mobile.md) |
| `vision` | Multimodal | `GEMINI_API_KEY` | 1 | [vision.md](vision.md) |

**Total: 25 herramientas expuestas al modelo.**

## Mapa de herramientas

| Herramienta | Plugin | Tipo |
|---|---|---|
| `open_application` | pc_control | síncrona |
| `set_volume_mute` | pc_control | síncrona |
| `execute_command` | pc_control | síncrona |
| `open_url` | pc_control | síncrona |
| `search_google` | pc_control | síncrona |
| `create_note` | obsidian | síncrona |
| `read_note` | obsidian | síncrona |
| `search_notes` | obsidian | síncrona |
| `get_weather` | weather | síncrona |
| `remember_note` | memory | síncrona |
| `add_todo_task` | memory | síncrona |
| `complete_todo_task` | memory | síncrona |
| `log_workout` | memory | síncrona |
| `spotify_play` | spotify | síncrona |
| `spotify_pause` | spotify | síncrona |
| `spotify_resume` | spotify | síncrona |
| `spotify_next` | spotify | síncrona |
| `spotify_previous` | spotify | síncrona |
| `spotify_current` | spotify | síncrona |
| `spotify_volume_up` | spotify | síncrona |
| `spotify_volume_down` | spotify | síncrona |
| `spotify_set_volume` | spotify | síncrona |
| `gmail_recent_emails` | google_workspace | síncrona |
| `calendar_upcoming_events` | google_workspace | síncrona |
| `calendar_create_event` | google_workspace | síncrona |
| `send_mobile_notification` | mobile | síncrona |
| `send_gym_routine_to_phone` | mobile | síncrona |
| `mobile_adb_action` | mobile | síncrona |
| `analyze_image` | vision | asíncrona |

## Estructura común

```
src/plugins/<nombre>/
└── plugin.py        # clase <Nombre>Plugin(PluginBase)
```

No hay `__init__.py` en las carpetas de plugins. La importación se hace por ruta
completa:

```python
from src.plugins.weather.plugin import WeatherPlugin
```

## Convenciones de retorno

Todas las herramientas devuelven `str` (o `dict` en caso de error del gestor).
Los mensajes están redactados en español y pensados para que el modelo los lea y
los resuma al usuario.

Ejemplo:

```python
return f"El clima en {city} es {desc}. Temperatura actual: {temp}°C ..."
```

No se lanzan excepciones hacia el modelo: cada plugin captura sus errores y
devuelve un texto explicativo. Si aun así se escapa una, `PluginManager` la
convierte en `{"error": ...}`.

## Cómo leer estas fichas

Cada documento de plugin contiene:

1. Qué hace y para qué sirve.
2. Dependencias y variables de entorno.
3. Tabla de herramientas con parámetros y valores de retorno.
4. Detalles de implementación relevantes.
5. Limitaciones y comportamientos a tener en cuenta.

Continúa en [pc-control.md](pc-control.md).
