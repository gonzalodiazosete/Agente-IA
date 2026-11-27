# 04 · Núcleo

El núcleo (`src/core/`) contiene las cuatro piezas sobre las que se apoya todo
lo demás: el cliente de Gemini, la memoria, el contrato de plugins y el gestor
de plugins.

---

## `GeminiLiveClient` — `src/core/gemini_live.py`

Cliente de la **Gemini Live API** basado en `google-genai`. Mantiene una sesión
WebSocket continua, envía entrada del usuario y distribuye la salida entre
audio, texto y llamadas a herramientas.

### Construcción

```python
GeminiLiveClient(
    memory_manager=...,
    plugin_manager=...,
    playback=...,
    model_name="gemini-3.8-live",
    api_key=None,          # por defecto, GEMINI_API_KEY
    audio_queue=None,      # opcional, hoy sin uso
)
```

### Callbacks públicos

| Callback | Firma | Propósito |
|---|---|---|
| `on_text_received` | `(speaker: str, text: str)` | Añadir texto al chat |
| `on_state_changed` | `(state: str)` | Actualizar el indicador de estado |
| `on_error` | `(error: str)` | Mostrar errores en la UI |

### Métodos

| Método | Descripción |
|---|---|
| `connect()` | Crea el cliente, construye la configuración Live, abre la sesión y lanza `_listen_loop`. Devuelve `bool` |
| `send_audio_chunk(pcm_bytes)` | Envía un bloque PCM como `audio/pcm;rate=16000`, salvo que se esté procesando una herramienta |
| `send_text_message(text, image_data=None, mime_type="image/jpeg")` | Envía texto, o imagen + texto en un solo turno si hay imagen |
| `disconnect()` | Cancela la tarea de recepción y cierra el gestor de contexto |
| `_listen_loop()` | Bucle interno de recepción y despacho |

### Configuración de la sesión

En `connect()` se envía a la API:

- `response_modalities=["AUDIO"]`: la respuesta principal es voz.
- `speech_config`: voz prebuilt elegida por el usuario (`Puck`, `Fenrir`, …).
- `system_instruction`: generado por `MemoryManager.build_system_instruction()`.
- `tools`: lista de ejecutores Python de los plugins activos.
- `realtime_input_config`: VAD automático con interrupción al inicio de habla
  (ver [03 · Arquitectura](03-arquitectura-y-flujo.md#barge-in-interrupción)).

### Bucle de recepción

`session.receive()` termina al finalizar cada turno, de modo que el cliente lo
envuelve en `while self.is_connected` para mantener la escucha. Por cada
respuesta:

1. **`server_content.interrupted`** → `playback.clear()`, estado `listening`,
   se descarta el resto del mensaje.
2. **`model_turn.parts`**
   - `inline_data` → estado `speaking` y `playback.put_audio(...)`.
   - `text` → se emite como `"Jarvis"`.
3. **`input_transcription`** → se emite como `"Gonzalo (Voz)"` si el servidor lo
   proporciona.
4. **`turn_complete`** → estado `idle`.
5. **`tool_call`** → estado `thinking`, se ejecuta cada función, se responde con
   `send_tool_response`, estado `listening`.

### Notas de implementación

- La etiqueta del asistente en el chat está escrita como `"Jarvis"` y la del
  usuario como `"Gonzalo (Voz)"`, independientemente del nombre configurado.
- El gestor de contexto de la sesión se guarda en `self._session_cm` para que
  Python no lo recoja y cierre la conexión al salir de `connect()`.
- `is_processing_tool` evita enviar audio mientras se escribe una respuesta de
  herramienta en la sesión.
- No hay reconexión automática: si la sesión cae, la app sigue abierta pero sin
  asistente hasta reiniciar.
- `audio_queue` está previsto para vaciar audio pendiente durante un tool call,
  pero `main.py` lo deja en `None`.

---

## `MemoryManager` — `src/core/memory_manager.py`

Gestiona la memoria persistente en JSON y construye el prompt de sistema.

### Estructura por defecto

```json
{
  "user_profile": {
    "name": "Gonzalo",
    "location": { "city": "Madrid", "country": "Spain" },
    "preferences": {
      "language": "es",
      "music_genres": [],
      "communication_style": "conciso, natural y directo"
    }
  },
  "fitness_and_health": { "routines": {}, "recent_logs": [] },
  "tasks_and_goals": { "pending": [], "completed": [] },
  "contextual_notes": [],
  "system_settings": { "assistant_name": "Jarvis", "voice_name": "Puck" }
}
```

Al cargar, si falta alguna clave de primer nivel se añade con su valor por
defecto. **No** se hace una fusión profunda: si existe `user_profile` pero le
falta `location`, no se rellena.

### API pública

| Método | Efecto |
|---|---|
| `save()` | Escribe `self.data` en disco |
| `get_user_name()` | Nombre del usuario (por defecto `Gonzalo`) |
| `get_assistant_name()` / `set_assistant_name(name)` | Nombre del asistente |
| `get_voice_name()` / `set_voice_name(voice)` | Voz de Gemini |
| `add_contextual_note(topic, fact)` | Añade nota con `id`, `topic`, `fact`, `updated_at` |
| `add_task(task)` | Añade tarea pendiente con `created_at` |
| `complete_task(substring)` | Mueve la primera tarea que contenga el texto a `completed` |
| `add_fitness_log(activity, details)` | Añade registro con `timestamp` |
| `build_system_instruction()` | Devuelve el prompt de sistema completo |

Cada operación de escritura llama a `save()`, así que no hay cambios en memoria
sin persistir.

### Prompt de sistema

`build_system_instruction()` construye un texto con:

- Nombre del asistente y del usuario.
- Estilo de comunicación (`communication_style`).
- Ciudad y país.
- Idioma principal (español, fijo).
- Lista de tareas pendientes.
- Notas contextuales con formato `- [tema]: hecho`.
- Directrices: respuestas concisas para voz, uso de herramientas, tratamiento de
  imágenes.
- **Árbol fijo del vault de Obsidian** con las carpetas del usuario y la regla
  de elegir la más específica.

El árbol de Obsidian está escrito en el código, no se descubre del sistema de
archivos. Si cambia la estructura del vault hay que editar este método.

### Persistencia

- Ruta por defecto: `data/memory.json`.
- Se crea el directorio si no existe.
- Si el JSON está corrupto, se imprime el error y **se sobrescribe** con la
  estructura por defecto (`_save_memory(DEFAULT_MEMORY_STRUCTURE)`).
- `data/memory.json` está en `.gitignore`.

---

## `PluginBase` — `src/core/plugin_base.py`

Clase abstracta que define el contrato mínimo de un plugin.

```python
class PluginBase(ABC):
    @property
    @abstractmethod
    def name(self) -> str: ...

    @property
    @abstractmethod
    def description(self) -> str: ...

    @abstractmethod
    def get_tools(self) -> List[Dict[str, Any]]: ...

    @abstractmethod
    def get_executors(self) -> Dict[str, Callable[..., Any]]: ...
```

| Miembro | Uso real |
|---|---|
| `name` | Clave con la que se registra el plugin y se activa/desactiva |
| `description` | Informativo; no se envía a Gemini |
| `get_tools()` | Los ocho plugins devuelven `[]`; el sistema usa los ejecutores |
| `get_executors()` | Diccionario `nombre_expuesto → función Python` |

### Cómo se convierten los ejecutores en herramientas

`PluginManager.get_gemini_tools()` devuelve las **funciones Python**. El SDK
`google-genai` inspecciona sus type hints y su docstring para generar las
declaraciones de funciones. Por eso cada método de plugin:

- Tiene anotaciones de tipo en los parámetros.
- Documenta cada parámetro en una sección `Args:`.
- Devuelve una cadena de texto (o un `dict`) que el modelo puede leer.

Si un ejecutor se registra con un nombre distinto al del método, el nombre que
ve Gemini es la clave del diccionario.

---

## `PluginManager` — `src/core/plugin_manager.py`

Administra el ciclo de vida y la ejecución de los plugins.

### Estado interno

| Atributo | Contenido |
|---|---|
| `plugins` | `dict[nombre, instancia]` con todos los plugins registrados |
| `active_plugins` | `set[nombre]` de los que se exponen a Gemini |
| `executors` | `dict[nombre_expuesto, callable]` global |

### Métodos

| Método | Comportamiento |
|---|---|
| `register_plugin(plugin)` | Añade a `plugins`, marca como activo y registra **todos** sus ejecutores |
| `enable_plugin(name)` | Añade a `active_plugins` si existe |
| `disable_plugin(name)` | Quita de `active_plugins` |
| `get_gemini_tools()` | Devuelve las funciones de los plugins activos |
| `execute_tool_call(name, args)` | Busca el ejecutor, lo invoca y captura excepciones |

### Detalle importante sobre desactivar plugins

`disable_plugin()` solo elimina el nombre de `active_plugins`. Los ejecutores
siguen en `self.executors`, y `execute_tool_call()` **no comprueba** si el
plugin está activo. Consecuencia:

- Al reconectar, Gemini deja de ver las herramientas del plugin desactivado.
- Si el modelo (o una llamada manual) usa el nombre de una herramienta
  desactivada, se ejecuta igualmente.

Para desactivar de verdad habría que filtrar también los ejecutores o
comprobarlo en `execute_tool_call()`.

### Ejecución síncrona y asíncrona

```python
if inspect.iscoroutinefunction(executor):
    res = await executor(**args)
else:
    res = executor(**args)
```

Cualquier plugin puede exponer funciones `async`; el gestor las espera. Si
`args` contiene claves que la función no acepta, se lanza `TypeError`, se captura
y se devuelve como error al modelo.

### Orden de exposición

`get_gemini_tools()` itera sobre un `set` (`active_plugins`), por lo que el orden
de las herramientas no es determinista. No afecta al funcionamiento, pero
conviene saberlo al depurar.

Continúa en [05 · Audio](05-audio.md).
