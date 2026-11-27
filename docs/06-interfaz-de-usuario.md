# 06 · Interfaz de usuario

La interfaz es una ventana PyQt6 con tema oscuro, complementada por un diálogo
de ajustes y un icono en la bandeja del sistema. Toda la UI vive en
`src/ui/`.

---

## Ventana principal — `src/ui/main_window.py`

### Composición

```
┌─────────────────────────────────────────────────────────────┐
│ ⚡ Zodi                        ● En reposo      ⚙ Ajustes  │  barra superior
├─────────────────────────────────────────────────────────────┤
│                                                             │
│  Gonzalo: hola                                              │
│  Jarvis: hola, ¿en qué te ayudo?                            │  chat
│  Sistema: Imagen adjuntada: captura.png                     │
│                                                             │
├─────────────────────────────────────────────────────────────┤
│ 📎 Arrastra un archivo o documento aquí...      [Adjuntar] │  zona de adjuntos
├─────────────────────────────────────────────────────────────┤
│ [🎤 Mic: OFF] [Escribe un mensaje o habla...]      [Enviar] │  controles
└─────────────────────────────────────────────────────────────┘
```

La ventana mide 700 × 600 por defecto, acepta arrastrar y soltar y se puede
ocultar a la bandeja.

### `UISignals`

`QObject` con tres señales:

| Señal | Firma | Uso |
|---|---|---|
| `text_received` | `(str, str)` | Añadir un mensaje al chat |
| `state_changed` | `(str)` | Actualizar el indicador de estado |
| `error_occurred` | `(str)` | Mostrar un error en el chat |

Se usan para que las llamadas desde tareas asíncronas no manipulen widgets
directamente: el cliente Gemini emite señales y Qt las entrega en el hilo de la
interfaz.

### Conexión con el cliente Gemini

En `setup_signals()`:

```python
self.gemini_client.on_text_received = lambda spk, txt: self.signals.text_received.emit(spk, txt)
self.gemini_client.on_state_changed = lambda st: self.signals.state_changed.emit(st)
self.gemini_client.on_error = lambda err: self.signals.error_occurred.emit(err)
self.audio_playback.on_playback_state_change = lambda playing: (
    self.signals.state_changed.emit("speaking" if playing else "idle")
)
```

### Chat

- `QTextEdit` de solo lectura.
- Cada mensaje se añade como HTML con el nombre en negrita.
- Colores:
  - Asistente (`"Jarvis"` en el texto): azul `#60a5fa`.
  - Usuario: verde `#34d399`.
  - Voz transcrita (`"Voz"` en el texto): rosa `#f472b6`.
  - Errores: rojo `#ef4444`.
- El historial **no se guarda**: al cerrar la aplicación se pierde.

### Micrófono

- Botón conmutable con dos estilos (`micButtonMuted` / `micButtonActive`).
- Al activarlo: `audio_capture.toggle_mute()`, texto «🎤 Mic: ON» y estado
  «Escuchando».
- Al desactivarlo: texto «🎤 Mic: OFF» y estado «En reposo».
- Arranca siempre en OFF.

### Envío de texto

- Enter en el campo o botón «Enviar».
- Se ignora un mensaje vacío.
- Se muestra el mensaje como del usuario y se lanza
  `asyncio.create_task(gemini_client.send_text_message(text))`.

### Adjuntos

La ventana acepta archivos de tres formas:

1. **Botón «Adjuntar»** → `QFileDialog`.
2. **Arrastrar y soltar** → `dragEnterEvent` / `dropEvent`; acepta una o varias
   URLs locales.
3. **`Ctrl+V`** → filtro de eventos global instalado en la `QApplication`.

#### `Ctrl+V`

`eventFilter` intercepta `Ctrl+V` cuando la ventana está activa, consulta el
portapapeles con `QApplication.clipboard().image()` y, si hay imagen, la guarda
como PNG en memoria y llama a `attach_image` con el nombre
`imagen_portapapeles.png`. Si no hay imagen, deja pasar el evento para que el
campo de texto pegue texto normal.

#### Clasificación de archivos

| Tipo | Detección | Tratamiento |
|---|---|---|
| Imagen | `.png`, `.jpg`, `.jpeg`, `.webp` | Se comprime y se envía en la sesión Live |
| PDF | `.pdf` | Se extrae el texto con `pypdf` |
| Texto/código | Extensión en `TEXT_EXTENSIONS` o MIME `text/*` | Se lee como UTF-8 |
| Desconocido | Sin extensión conocida | Se intenta decodificar UTF-8; si falla, error |

`TEXT_EXTENSIONS` cubre texto, Markdown, Python, JSON, CSV, XML, HTML, CSS, JS,
TS, YAML, INI, TOML, SQL, shells, Java, C/C++, C#, Go, Rust, Ruby, PHP, Swift,
Kotlin, R, LaTeX, `.env`, `.gitignore` y `.dockerfile`.

`TEXT_MIME_TYPES` añade JSON, XML, JavaScript, YAML, shell y SQL cuando el MIME
no empieza por `text/`.

#### Imágenes

`attach_image(file_name, image_bytes, mime_type, source)`:

1. Recupera el plugin `vision` de `PluginManager`.
2. Llama a `vision_plugin.set_last_image(...)`, que devuelve la imagen
   comprimida y la guarda para `analyze_image`.
3. Actualiza la etiqueta de adjunto y muestra dos mensajes en el chat: uno del
   sistema y otro del usuario con `📎 nombre`.
4. Envía un único mensaje a Gemini con la imagen y el texto de aviso.

La compresión se hace **una sola vez**: la misma versión se guarda para la
herramienta y se envía al modelo.

#### Documentos y texto

Se muestra el nombre, se añade al chat y se envía:

```
[Archivo adjunto: nombre]
Contenido:
<texto>
```

En PDF y texto no hay límite explícito de tamaño; un archivo muy grande puede
superar el contexto del modelo.

### Ajustes

«⚙ Ajustes» abre `SettingsDialog`. Si se acepta, se actualizan el título de la
ventana y la etiqueta superior con el nuevo nombre.

### Modo juego / pausa

La bandeja llama a `on_game_mode_toggle(is_paused)`:

- **Pausar:** silencia el micrófono, desmarca el botón, muestra «🎤 Mic:
  OFF (Pausado)» y estado «Desconectado».
- **Reanudar:** deja el botón en «🎤 Mic: OFF» y estado «En reposo». No reactiva
  el micrófono automáticamente.

### Cierre

`closeEvent`:

- Si el icono de bandeja está visible, **oculta** la ventana y ignora el cierre.
- Si no, acepta el cierre.

No se llama a `gemini_client.disconnect()` ni se detienen los streams de audio.

---

## Diálogo de ajustes — `src/ui/settings_dialog.py`

Tamaño 450 × 400, dos grupos:

### Personalización del asistente

| Campo | Tipo | Persistencia |
|---|---|---|
| Nombre del asistente | `QLineEdit` | `memory.json` → `system_settings.assistant_name` |
| Voz de Gemini | `QComboBox` | `memory.json` → `system_settings.voice_name` |

Voces disponibles: **Puck, Charon, Kore, Fenrir, Aoede**.

### Integraciones y rutas

| Campo | Tipo | Persistencia |
|---|---|---|
| Ruta del vault de Obsidian | `QLineEdit` + «Examinar...» | Solo `os.environ` del proceso |

Al guardar:

1. Si el nombre no está vacío, se guarda.
2. Se guarda la voz.
3. Se asigna `os.environ["OBSIDIAN_VAULT_PATH"] = ruta`.
4. Se muestra un `QMessageBox` informativo y se acepta el diálogo.

> La ruta de Obsidian no se escribe en `.env` ni se aplica al plugin ya
> instanciado, que leyó la variable en su constructor. Para que tenga efecto hay
> que reiniciar Zodi. Lo mismo ocurre con el nombre y la voz: la sesión Live ya
> está abierta con el prompt y la voz anteriores, así que el cambio se aplica al
> reconectar.

---

## Bandeja del sistema — `src/ui/system_tray.py`

### Icono

`create_tray_icon_pixmap(color)` dibuja un círculo de 32 × 32 con borde blanco.
No se carga ningún archivo de imagen: el icono se genera con `QPainter`.

### Menú

| Acción | Efecto |
|---|---|
| Mostrar Zodi | Muestra y activa la ventana |
| Pausar Asistente (Modo Juego) | Silencia el micrófono y cambia el icono a rojo |
| Salir | `QApplication.quit()` |

Al reanudar, el texto vuelve a «Pausar Asistente (Modo Juego)» y el icono a azul.

### Interacción

Un clic en el icono alterna entre mostrar y ocultar la ventana.

### Notificaciones

Al pausar/reanudar se muestra una notificación del sistema durante 2 segundos.
El texto de pausa dice «para liberar recursos», aunque en la práctica solo se
silencia el micrófono: la sesión Live y los streams siguen activos.

---

## Estilos — `src/ui/styles.qss`

Tema oscuro basado en una paleta azul:

| Elemento | Color |
|---|---|
| Fondo de ventana | `#0f111a` |
| Texto general | `#c3ccdb` |
| Paneles y chat | `#16192b` |
| Bordes | `#282d47` |
| Acento / botones | `#2563eb` → `#3b82f6` |
| Título | `#60a5fa` |
| Micrófono apagado | `#374151` |
| Micrófono activo | `#dc2626` |

Incluye estilos para `QMainWindow`, `QWidget`, `QTextEdit`, `QListWidget`,
`QLineEdit`, `QPushButton`, los dos estados del botón de micrófono,
`statusLabel`, `titleLabel`, `QDialog` y `QGroupBox`.

El QSS se carga desde `main.py`:

```python
qss_path = "src/ui/styles.qss"
if os.path.exists(qss_path):
    with open(qss_path, "r", encoding="utf-8") as f:
        window.setStyleSheet(f.read())
```

Al ser una ruta relativa, **hay que ejecutar desde la raíz del proyecto** (lo
que hace `launch.bat`). En caso contrario no se aplica el tema.

---

## Detalles de experiencia de uso

- La ventana no muestra el historial de conversaciones anteriores.
- No hay botón de «detener respuesta»; la interrupción es por voz.
- No hay indicador de nivel de micrófono ni de conexión real (solo estados
  lógicos).
- El botón de ajustes está siempre disponible.
- Los errores se mezclan en el chat con etiqueta «Sistema (Error)».
- La UI no bloquea durante las llamadas a herramientas: el estado pasa a
  «Pensando» y se reanuda al terminar.

Continúa en [07 · Sistema de plugins](07-sistema-de-plugins.md).
