# 13 · Notas y limitaciones

Este documento recoge comportamientos observados en la versión 1.0.0 que
conviene conocer antes de modificar o ampliar Zodi. No es una lista de deseos:
todo lo indicado está contrastado con el código actual.

---

## Configuración

### `config/settings.json` no se usa

Ningún módulo lo abre. El modelo, el audio y los plugins activos se definen en
`main.py` o en los constructores. Editar ese archivo no cambia nada.

| Dato | Fuente real |
|---|---|
| Nombre y voz | `data/memory.json` |
| Modelo | `main.py` |
| Audio | Constructores de `AudioCapture` / `AudioPlayback` |
| Plugins activos | Registro explícito en `main.py` |

### El modelo está fijado en el código

```python
model_name="gemini-3.8-live"
```

No hay variable de entorno ni lectura de configuración. Cambiarlo exige editar
`main.py` y reiniciar.

### Los cambios de ajustes no se aplican en caliente

- **Nombre y voz:** se guardan en `memory.json`, pero la sesión Live ya está
  abierta con el prompt y la voz anteriores. El cambio se nota al reconectar.
- **Ruta de Obsidian:** se asigna a `os.environ`, pero `ObsidianPlugin` ya leyó
  la variable en su constructor. Requiere reiniciar Zodi.
- La ruta de Obsidian **no se persiste** en `.env`; al cerrar se pierde.

### `.env.example` está incompleto

No incluye `MOBILE_NTFY_TOPIC` ni `TASKER_WEBHOOK_URL`, que sí se leen en
`MobilePlugin`.

---

## Código y mantenimiento

### Archivos `* copy.py`

El repositorio incluye:

- `src/core/gemini_live copy.py`
- `src/audio/playback copy.py`

Son copias de trabajo antiguas. **No se importan en ninguna parte** y no forman
parte de la aplicación. Además, `gemini_live copy.py` tiene un error de
indentación (`async def connect` seguido de un bloque sin indentar), por lo que
ni siquiera compilaría si se importara.

Se pueden eliminar sin afectar al funcionamiento. Si se quieren conservar como
histórico, conviene moverlas fuera de `src/` para que no confundan.

### Versión desincronizada

- El tag de git es `v1.0.0`.
- `src/__init__.py` declara `__version__ = "0.1.0"`.
- `launch.bat` contiene una ruta absoluta `C:\Users\gonza\Zodi`.

No hay un único lugar del que leer la versión.

### `get_tools()` es un contrato muerto

Los ocho plugins devuelven `[]`. El sistema funciona porque
`PluginManager.get_gemini_tools()` usa `get_executors()`.

Mantener `get_tools()` en la interfaz abstracta es confuso: un plugin nuevo puede
implementarlo pensando que expone herramientas y no será así.

### Desactivar un plugin no impide su ejecución

`disable_plugin()` solo lo quita de `active_plugins`. Los ejecutores siguen en
`executors` y `execute_tool_call()` no comprueba el estado. Si el modelo ya
conoce la herramienta o se llama manualmente, se ejecuta igual.

### No hay cierre ordenado

- `GeminiLiveClient.disconnect()` no se llama desde ningún sitio.
- `VisionPlugin.close()` tampoco.
- Los streams de audio no se detienen explícitamente.
- «Salir» ejecuta `QApplication.quit()` y el proceso termina.

En la práctica el sistema libera los recursos, pero no se cierra la sesión
WebSocket ni se vacía la cola de reproducción de forma controlada.

### No hay reconexión

La conexión se intenta una vez al arrancar. Si el WebSocket cae o la API devuelve
un error en `_listen_loop`, `is_connected` pasa a `False` y la app sigue abierta
sin asistente. Hay que reiniciar.

### No hay tests

No existen pruebas automatizadas ni carpeta `tests/`. Cualquier cambio se valida
manualmente.

### Imports y dependencias sin uso

| Elemento | Observación |
|---|---|
| `numpy` | En `requirements.txt`, no se usa en el código actual |
| `threading` | Importado en `playback.py`, sin uso |
| `os` | Importado en `pc_control/plugin.py`, sin uso |
| `input_audio_transcription` | No se configura en la sesión Live |

---

## Conversación y UI

### Etiquetas fijas en el chat

`GeminiLiveClient` emite:

```python
self._emit_text("Jarvis", part.text)
self._emit_text("Gonzalo (Voz)", ...)
```

Aunque el asistente se llame «Zodi» y el usuario cambie su nombre, el chat
seguirá mostrando «Jarvis» y «Gonzalo (Voz)». El color del mensaje también se
decide buscando `"Jarvis"` en el texto.

### Transcripción de voz no solicitada

El bucle lee `server_content.input_transcription`, pero `LiveConnectConfig` no
activa `input_audio_transcription`. Es probable que el servidor no envíe
transcripciones y que el usuario no vea por escrito lo que dijo por voz. El
código está preparado por si se habilita.

### El historial no persiste

El `QTextEdit` guarda solo la sesión actual. Al cerrar, se pierde todo. La sesión
Live tampoco se reanuda: al reconectar se empieza de cero con el prompt de
sistema.

### El modo pausa no libera recursos

El texto de la notificación dice «para liberar recursos», pero solo se silencia
el micrófono. La sesión Live, los streams y los plugins siguen activos. Al
reanudar, el micrófono sigue en OFF.

### Sin límite de tamaño en adjuntos de texto

PDF y archivos de texto se envían completos. Un documento muy grande puede
superar el contexto del modelo o tardar demasiado.

### Dependencia de rutas relativas

`main.py` usa `data/memory.json` y `src/ui/styles.qss` como rutas relativas. Hay
que ejecutar desde la raíz del proyecto o el tema y la memoria apuntarán a otro
sitio. `launch.bat` lo resuelve con un `cd` absoluto.

### Sin selección de dispositivos ni cancelación de eco

Se usa el dispositivo predeterminado del sistema. Con altavoces, Zodi puede oírse
a sí mismo y el VAD puede interrumpir respuestas. Se recomienda usar auriculares.

---

## Seguridad

### Ejecución sin confirmación

`pc_control` permite:

- `execute_command`: PowerShell arbitrario, timeout de 10 s.
- `open_application`: `subprocess.Popen(f"start {app_name}", shell=True)`.

No hay lista blanca, sandbox ni confirmación del usuario. El modelo decide y la
acción se ejecuta.

### Riesgo de inyección de prompt

Todo lo que entra en el contexto puede intentar dirigir al modelo:

- Correos de Gmail.
- Notas de Obsidian.
- Contenido de archivos adjuntos.
- Páginas abiertas.

Una instrucción maliciosa dentro de un correo podría pedir a Zodi que ejecute un
comando. No hay separación entre «datos» e «instrucciones».

### Servicios externos

- `ntfy.sh` usa un tópico público por defecto (`zodi_gonzalo_alerts`). Cualquiera
  que lo conozca puede suscribirse y leer las notificaciones.
- Las claves viajan a Google, OpenWeatherMap y Spotify según el plugin.
- No hay cifrado local de `memory.json` ni del token de Google.

### Archivos sensibles no ignorados

`config/google_token.json` y `.cache` (token de Spotify) no están en
`.gitignore`. Conviene añadirlos.

---

## Plugins concretos

### `pc_control`

- `set_volume_mute` envía siempre un **toggle**, no un estado absoluto. El
  parámetro `mute` solo cambia el texto de respuesta.
- `execute_command` trunca la salida a 500 caracteres y no devuelve el código de
  salida.
- `open_application` no confirma que la app se haya abierto.

### `obsidian`

- `create_note` sobrescribe notas existentes sin avisar.
- `read_note` trunca a 2000 caracteres y devuelve la primera coincidencia.
- No hay edición ni borrado.
- El árbol de carpetas del prompt está hardcodeado.

### `weather`

- Solo clima actual, sin pronóstico.
- Si OpenWeatherMap falla, no cae a wttr.in; devuelve el error.

### `memory`

- `complete_todo_task` usa coincidencia por subcadena y completa la primera.
- No hay consulta, edición ni borrado.
- Si el JSON se corrompe, se reemplaza por la estructura por defecto sin
  conservar una copia.

### `spotify`

- Solo busca canciones, no artistas ni playlists.
- Requiere dispositivo activo y cuenta Premium para controlar reproducción.
- `open_browser=False` puede complicar la primera autorización.
- El token `.cache` no está ignorado por git.

### `google_workspace`

- No refresca el token: si caduca, hay que regenerar el archivo.
- Gmail es solo lectura y solo lista la bandeja de entrada.
- La zona horaria de los eventos nuevos es siempre `Europe/Madrid`.
- No se piden permisos para leer el calendario completo.

### `mobile`

- El docstring de `mobile_adb_action` menciona `keyevent`, pero no está
  implementado.
- Los nombres «Gonzalo» y «Jarvis» están fijos en la rutina de gimnasio.
- El tópico ntfy es público y conocido por defecto.
- No hay comunicación de vuelta del móvil a Zodi.

### `vision`

- Solo se guarda la última imagen.
- `analyze_image` siempre analiza esa última imagen, no una concreta.
- El cliente HTTP no se cierra.
- La cadena de modelos y los tiempos de enfriamiento dependen de la clave y del
  momento en que se midieron; pueden cambiar con la API.

---

## Prioridades sugeridas para la siguiente versión

Ordenadas por relación entre impacto y esfuerzo:

1. **Cerrar la sesión y los streams al salir** (`aboutToQuit` → `disconnect`,
   `stop`).
2. **Añadir `config/google_token.json` y `.cache` a `.gitignore`**.
3. **Unificar la configuración**: leer `settings.json` o eliminar el archivo y
   documentar las fuentes reales.
4. **Sustituir etiquetas fijas** «Jarvis» / «Gonzalo» por el nombre configurado.
5. **Hacer que `disable_plugin` impida la ejecución**.
6. **Persistir el historial del chat** o dejar claro que es efímero.
7. **Pedir confirmación para `execute_command` y `open_application`**.
8. **Eliminar los `* copy.py`**.
9. **Sincronizar `__version__` con el tag**.
10. **Añadir tests** para memoria, plugins y construcción del prompt.
11. **Habilitar la transcripción de entrada** si se quiere ver la voz por
    escrito.
12. **Reconexión automática** con backoff.
13. **Selección de dispositivos de audio** y cancelación de eco.
14. **Límite de tamaño para adjuntos de texto**.

---

## Resumen

Zodi 1.0.0 es funcional y cubre el flujo principal: voz en tiempo real, texto,
imágenes, memoria y herramientas. Las limitaciones no impiden su uso, pero
afectan sobre todo a:

- **Configuración**: hay dos fuentes y una de ellas no se usa.
- **Ciclo de vida**: no hay cierre ordenado ni reconexión.
- **Personalización**: algunos nombres están fijos en el código.
- **Seguridad**: las acciones del PC se ejecutan sin confirmación.

Tenerlas documentadas evita sorpresas y facilita priorizar el siguiente
iteración.

---

Volver al [índice de documentación](README.md).
