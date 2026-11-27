# 03 · Arquitectura y flujo

## Vista de componentes

```
┌───────────────────────────────────────────────────────────────┐
│                        MainWindow (PyQt6)                     │
│  chat · estado · micrófono · adjuntos · ajustes · bandeja     │
└───────────────┬───────────────────────────────┬───────────────┘
                │ callbacks / señales           │ adjuntos
                ▼                               ▼
┌───────────────────────────────┐   ┌───────────────────────────┐
│       GeminiLiveClient        │   │      VisionPlugin         │
│  WebSocket · VAD · tools      │   │ compresión + analyze_image│
└───┬───────────┬───────────┬───┘   └───────────────────────────┘
    │           │           │
    │ audio in  │ audio out │ tools
    ▼           ▼           ▼
┌─────────┐ ┌─────────┐ ┌──────────────────┐
│ Capture │ │Playback │ │  PluginManager   │
│ mic PCM │ │ altavoz │ │ 8 plugins        │
└─────────┘ └─────────┘ └────────┬─────────┘
                                 │
                     ┌───────────┴────────────┐
                     ▼                        ▼
              MemoryManager            Windows / APIs
              memory.json              externas (clima,
              prompt de sistema        Spotify, Google…)
```

## Responsabilidades

| Componente | Hace | No hace |
|---|---|---|
| `main.py` | Componer objetos y arrancar el bucle | Lógica de negocio |
| `MainWindow` | Mostrar estado y capturar entrada del usuario | Hablar con Gemini directamente |
| `GeminiLiveClient` | Transporte Live, estados y despacho de herramientas | Ejecutar acciones concretas |
| `PluginManager` | Registrar y ejecutar herramientas | Decidir cuándo usarlas |
| `MemoryManager` | Persistir y construir contexto | Llamar a la API |
| `AudioCapture` / `AudioPlayback` | Mover PCM entre dispositivo y app | Codificar o decodificar voz |
| Plugins | Ejecutar una acción concreta | Gestionar la conversación |

## Secuencia de arranque

1. `main.py` ejecuta `load_dotenv()` antes de importar el resto de módulos, para
   que los plugins lean las variables de entorno al construirse.
2. Se crea `MemoryManager("data/memory.json")`. Si el archivo no existe, se
   escribe la estructura por defecto.
3. Se crea `PluginManager` y se registran los ocho plugins con sus
   dependencias:
   - `MemoryPlugin(memory_manager)`
   - `PCControlPlugin()`
   - `ObsidianPlugin()`
   - `WeatherPlugin()`
   - `SpotifyPlugin()`
   - `GoogleWorkspacePlugin()`
   - `MobilePlugin()`
   - `VisionPlugin()`
4. Se crean `AudioCapture` y `AudioPlayback`, pero **no se llaman a `start()`
   todavía**.
5. Se crea `GeminiLiveClient` con el modelo `gemini-3.8-live` y callbacks aún
   vacíos.
6. Se define `on_audio_captured`, que reenvía cada bloque PCM al bucle de
   asyncio con `run_coroutine_threadsafe`.
7. Se arrancan captura y reproducción.
8. Se lanza `gemini_client.connect()` como tarea asíncrona.
9. Se construye `MainWindow`, que conecta señales y callbacks.
10. Se carga `src/ui/styles.qss`, se muestra la ventana y el bucle qasync se
    mantiene con `await asyncio.sleep(1)`.

> El orden importa: la ventana se crea después de lanzar la conexión, así que
> los primeros eventos de estado pueden llegar antes de que exista la UI. El
> cliente solo emite estados si los callbacks ya están asignados; como se
> asignan en el constructor de `MainWindow`, los eventos anteriores se pierden
> silenciosamente y la UI arranca en «Desconectado» hasta el primer cambio.

## Flujo de conversación por voz

```
Usuario habla
   │
   ▼
PortAudio (hilo propio)
   │  PCM 16 kHz int16
   ▼
AudioCapture._audio_callback
   │  on_audio_data(pcm)
   ▼
main.on_audio_captured
   │  run_coroutine_threadsafe(...)
   ▼
GeminiLiveClient.send_audio_chunk
   │  send_realtime_input(audio=Blob PCM 16 kHz)
   ▼
Gemini Live API (VAD en servidor)
   │
   ├── detecta inicio de habla ──► cancela turno si el modelo hablaba
   │                              (server_content.interrupted)
   ▼
GeminiLiveClient._listen_loop
   │  audio PCM 24 kHz
   ▼
AudioPlayback.put_audio → cola → callback → altavoces
```

### Estados

`GeminiLiveClient` emite uno de estos estados a la UI:

| Estado | Cuándo |
|---|---|
| `idle` | Conexión lista, turno completado, error o desconexión |
| `listening` | El usuario habla, se ha interrumpido o se acaba de responder a una herramienta |
| `thinking` | Se ha enviado un mensaje o se está ejecutando una herramienta |
| `speaking` | Llega audio del modelo |
| `disconnected` | Solo lo usa la UI al pausar desde la bandeja |

La ventana traduce cada estado a texto y color:

| Estado | Texto | Color |
|---|---|---|
| `idle` | ● En reposo | verde |
| `listening` | 🎤 Escuchando... | rojo |
| `thinking` | 🧠 Pensando... | ámbar |
| `speaking` | 🔊 Hablando... | azul |
| `disconnected` | ● Desconectado | gris |

## Flujo de un mensaje de texto

1. El usuario escribe y pulsa Enter o «Enviar».
2. `MainWindow.send_text_message` añade el mensaje al chat con el nombre del
   usuario y limpia el campo.
3. Se crea una tarea `asyncio` que llama a
   `GeminiLiveClient.send_text_message(text)`.
4. El cliente pone el estado en `thinking` y usa
   `session.send_realtime_input(text=text)`.
5. La respuesta llega por `_listen_loop` como audio y, si el servidor lo envía,
   como texto.

## Flujo con imagen

1. La imagen llega por arrastrar y soltar, selector o `Ctrl+V`.
2. `MainWindow.attach_image` pide a `VisionPlugin.set_last_image` una versión
   comprimida (máx. 1280 px de lado, JPEG calidad 85) y la guarda para
   `analyze_image`.
3. Se envía **un único turno** con `send_client_content`:
   - `Part.from_bytes` con la imagen.
   - `Part.from_text` con el aviso de que la imagen viaja en ese mensaje.
   - `turn_complete=True`.
4. El modelo ve la imagen y responde en la misma vuelta. No se crea un segundo
   cliente ni se hace una llamada REST adicional.
5. La herramienta `analyze_image` queda como segunda lectura opcional.

```
MainWindow ──► VisionPlugin.prepare_image (Pillow)
    │                 │
    │                 └── bytes JPEG + mime
    ▼
GeminiLiveClient.send_text_message(text, image_data, mime)
    │
    └── send_client_content(parts=[imagen, texto], turn_complete=True)
```

## Flujo de una herramienta (*function calling*)

```
Gemini responde tool_call
   │
   ▼
_listen_loop: estado = thinking, is_processing_tool = True
   │
   ▼
PluginManager.execute_tool_call(nombre, args)
   │
   ├── busca el ejecutor en self.executors
   ├── si es coroutine → await
   └── si es función normal → llamada directa
   │
   ▼
session.send_tool_response(FunctionResponse(...))
   │
   ▼
estado = listening
```

Detalles relevantes:

- El nombre que expone Gemini es la **clave del diccionario**
  `get_executors()`, no el nombre del método Python. Por ejemplo,
  `spotify_play` apunta a `self.play_music`.
- Si el ejecutor lanza una excepción, `PluginManager` la captura y devuelve
  `{"error": "..."}` al modelo, que puede explicar el fallo al usuario.
- Si la herramienta no existe, devuelve `{"error": "Herramienta 'X' no
  encontrada."}`.
- Mientras se ejecuta una herramienta, `send_audio_chunk` descarta audio
  (`is_processing_tool`), para no escribir en la sesión desde dos puntos a la
  vez.

## Barge-in (interrupción)

El VAD es **automático y del servidor**. En `connect()` se configura:

```python
activity_handling=types.ActivityHandling.START_OF_ACTIVITY_INTERRUPTS
automatic_activity_detection=types.AutomaticActivityDetection(
    disabled=False,
    start_of_speech_sensitivity=START_SENSITIVITY_HIGH,
    end_of_speech_sensitivity=END_SENSITIVITY_LOW,
    prefix_padding_ms=300,
    silence_duration_ms=1500,
)
```

- **Inicio de habla:** alta sensibilidad, para que el usuario no tenga que
  gritar.
- **Fin de habla:** baja sensibilidad y 1500 ms de silencio, para no cortar
  frases con pausas naturales.
- Cuando el servidor decide que el usuario ha interrumpido, envía
  `server_content.interrupted`. El cliente llama a `playback.clear()`, que vacía
  la cola y el buffer interno, y pasa a `listening`.

Sin ese vaciado, el audio ya encolado seguiría sonando hasta agotarse aunque el
servidor hubiera dejado de generar.

## Modelo de concurrencia

Hay tres contextos de ejecución:

| Contexto | Qué corre |
|---|---|
| Hilo principal de Qt + bucle qasync | UI, tareas asyncio y callbacks de la sesión Live |
| Hilo de callback de PortAudio (entrada) | `AudioCapture._audio_callback` |
| Hilo de callback de PortAudio (salida) | `AudioPlayback._audio_callback` |

Reglas de cruce:

- **PortAudio → asyncio:** `asyncio.run_coroutine_threadsafe(...)` en
  `main.on_audio_captured`. Se comprueba `is_connected` y que el bucle no esté
  cerrado antes de agendar.
- **Asyncio → Qt:** `UISignals`, un `QObject` con señales `text_received`,
  `state_changed` y `error_occurred`. Los callbacks del cliente emiten señales
  en lugar de tocar widgets directamente.
- **PortAudio → PortAudio:** la reproducción usa `queue.Queue`, segura entre
  hilos, más un `bytearray` interno que pertenece solo al callback de salida.
- **Micrófono:** `AudioCapture` también admite una `asyncio.Queue` mediante
  `set_async_queue`, pero `main.py` no la configura. Es una vía disponible sin
  uso actual.

## Manejo de errores

| Origen | Comportamiento |
|---|---|
| Falta `GEMINI_API_KEY` | `connect()` emite error y devuelve `False` |
| Falla la conexión WebSocket | Se emite error, `is_connected=False`, se registra traza |
| Error dentro de `_listen_loop` | Se emite error si seguía conectado; el bucle termina |
| Error al enviar audio | Se imprime en consola, no se propaga a la UI |
| Error al enviar texto/imagen | Se emite error a la UI |
| Error en una herramienta | Se devuelve `{"error": ...}` al modelo |
| Archivo ilegible | Se muestra error en el chat |
| Plugin opcional sin dependencias | Devuelve un mensaje explicativo al modelo |

## Apagado

No hay un cierre ordenado implementado. `MainWindow.closeEvent` oculta la
ventana si la bandeja está visible; «Salir» llama a `QApplication.quit()`.
`GeminiLiveClient.disconnect()` existe pero **no se invoca** desde ningún sitio,
y `VisionPlugin.close()` tampoco. En la práctica, el proceso termina y el
sistema libera los recursos, pero no se cierra la sesión WebSocket de forma
explícita ni se vacía la cola de audio.

Continúa en [04 · Núcleo](04-nucleo.md).
