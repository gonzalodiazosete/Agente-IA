# 05 · Audio

El audio es la parte más sensible a latencia de Zodi. Se trabaja siempre con
PCM en bruto, sin archivos temporales ni codificación de voz en el cliente: el
micrófono produce bytes, se envían a Gemini, y los bytes que devuelve Gemini se
empujan a la tarjeta de sonido.

---

## Formatos

| Dirección | Frecuencia | Canales | Muestreo | Tipo |
|---|---|---|---|---|
| Micrófono → Gemini | 16 000 Hz | 1 (mono) | 16 bits | PCM con signo |
| Gemini → altavoces | 24 000 Hz | 1 (mono) | 16 bits | PCM con signo |

El bloque de captura es de **1024 frames** (`chunk_size=1024`), es decir, unos
64 ms de audio a 16 kHz. La reproducción no fija `blocksize`: la determina
PortAudio.

`numpy` figura en `requirements.txt`, pero el código actual convierte a bytes
directamente con `indata.tobytes()`; no se hacen operaciones vectoriales.

---

## `AudioCapture` — `src/audio/capture.py`

### Configuración

```python
AudioCapture(
    sample_rate=16000,
    channels=1,
    chunk_size=1024,
    on_audio_data=None,
)
```

### Funcionamiento

1. `start()` abre un `sd.InputStream` con `dtype="int16"` y el callback
   `_audio_callback`.
2. El callback corre en un **hilo de PortAudio**, no en el hilo de Qt.
3. Si `is_muted` es `True`, el bloque se descarta. El estado inicial es
   **silenciado**: el usuario debe activar el micrófono con el botón.
4. Si hay `on_audio_data`, se invoca con los bytes PCM.
5. Si hay una `asyncio.Queue` configurada, se encola de forma segura con
   `loop.call_soon_threadsafe`.

### API

| Método | Efecto |
|---|---|
| `start()` | Abre y arranca el stream si no estaba en marcha |
| `stop()` | Para y cierra el stream |
| `toggle_mute()` | Invierte `is_muted` y devuelve el nuevo estado |
| `set_muted(bool)` | Fija el estado de silencio |
| `set_async_queue(queue, loop)` | Habilita la vía alternativa por cola asyncio |

### Detalles

- El stream **se abre al arrancar la aplicación** y permanece abierto aunque el
  micrófono esté silenciado. El mute se aplica descartando bloques, no cerrando
  el dispositivo. Esto evita el coste de abrir/cerrar el micrófono cada vez.
- `is_muted` no se persiste: al reiniciar, Zodi vuelve a empezar en silencio.
- Los avisos de overflow de PortAudio se ignoran deliberadamente.
- `asyncio` se importa aunque la cola opcional no se use en `main.py`.

### Conexión con Gemini

`main.py` define:

```python
def on_audio_captured(pcm_bytes: bytes) -> None:
    if not gemini_client.is_connected or loop.is_closed():
        return
    try:
        asyncio.run_coroutine_threadsafe(
            gemini_client.send_audio_chunk(pcm_bytes), loop
        )
    except RuntimeError:
        pass
```

El callback no bloquea el hilo de audio: agenda la corrutina y vuelve. El
`try/except RuntimeError` cubre el caso de que el bucle se cierre entre la
comprobación y el envío.

---

## `AudioPlayback` — `src/audio/playback.py`

### Configuración

```python
AudioPlayback(
    sample_rate=24000,
    channels=1,
    on_playback_state_change=None,
)
```

### Estructura interna

| Elemento | Tipo | Propósito |
|---|---|---|
| `audio_queue` | `queue.Queue` | Bloques PCM que llegan de Gemini |
| `_buffer` | `bytearray` | Resto de un bloque que no cupo en la llamada anterior |
| `stream` | `sd.RawOutputStream` | Salida a altavoces |
| `_is_playing` | `bool` | Para notificar cambios de estado una sola vez |

La cola es `queue.Queue`, segura entre el hilo de asyncio (productor) y el hilo
de PortAudio (consumidor).

### Callback de salida

En cada llamada:

1. Calcula `bytes_needed = frames * channels * 2`.
2. Extrae bloques de la cola hasta tener suficientes bytes o vaciar la cola.
3. Si hay suficientes:
   - Usa exactamente los bytes necesarios.
   - Conserva el sobrante en `_buffer`.
   - Notifica `True` la primera vez (comienza a sonar).
4. Si falta audio:
   - Reproduce lo disponible y rellena con ceros (silencio).
   - Si la cola se vació, notifica `False` (deja de sonar).

Así se evitan cortes y clics por bloques desalineados: el buffer absorbe la
diferencia entre el tamaño que pide PortAudio y el que entrega Gemini.

### API

| Método | Efecto |
|---|---|
| `start()` | Abre el `RawOutputStream` si no estaba abierto |
| `put_audio(pcm)` | Arranca el stream si hace falta y encola el bloque |
| `clear()` | Vacía cola y buffer, marca `_is_playing=False` y notifica |
| `stop()` | Limpia, cierra el stream y marca parado |
| `is_playing()` | Devuelve el estado actual |

### Barge-in

`clear()` es la pieza clave de la interrupción. Se llama desde
`GeminiLiveClient._listen_loop` al recibir `server_content.interrupted`:

```
Servidor detecta voz del usuario
   → interrupted
   → playback.clear()
   → se descarta todo el audio pendiente
   → estado "listening"
```

El audio que ya está en el dispositivo (unos pocos milisegundos) no se puede
retirar, pero el resto se descarta de inmediato.

### Notificación de estado

`on_playback_state_change(bool)` se asigna en `MainWindow.setup_signals` y emite
`speaking` o `idle` a la UI. Esto complementa los estados que envía el cliente:
cuando el buffer se queda sin audio, la interfaz vuelve a reposo aunque el turno
del modelo no haya terminado formalmente.

---

## Comportamiento práctico

| Situación | Qué ocurre |
|---|---|
| App recién abierta | Micrófono silenciado, estado «Desconectado» |
| Usuario activa mic | Se envían bloques a Gemini y el estado pasa a «Escuchando» |
| Usuario habla mientras Zodi responde | VAD del servidor interrumpe, `clear()` corta la voz |
| Zodi termina de hablar | El buffer se vacía y el estado vuelve a reposo |
| Se ejecuta una herramienta | Se deja de enviar micrófono hasta que termina |
| Se pausa desde la bandeja | `set_muted(True)` y estado «Desconectado» |
| Se reanuda desde la bandeja | El micrófono **sigue silenciado**; hay que activarlo a mano |

## Limitaciones conocidas

- No hay selección de dispositivo de entrada o salida: se usa el predeterminado
  del sistema.
- No hay cancelación de eco. Con altavoces y volumen alto, Zodi puede oírse a sí
  mismo; se recomienda auriculares.
- No hay control de ganancia ni normalización.
- No se persiste el estado del micrófono.
- El stream de captura se abre aunque nunca se active el micrófono.
- `playback.py` importa `threading` sin usarlo.

Continúa en [06 · Interfaz de usuario](06-interfaz-de-usuario.md).
