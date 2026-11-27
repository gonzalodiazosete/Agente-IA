# 01 · Visión general

## Qué es Zodi

Zodi es un **asistente personal de escritorio para Windows** que se ejecuta como
una aplicación nativa. No es un chatbot web ni un simple envoltorio de una API:
mantiene una sesión continua con la **Gemini Live API**, captura audio del
micrófono, reproduce la respuesta de voz del modelo, permite escribir mensajes,
adjuntar imágenes o documentos y ejecutar acciones en el sistema mediante
herramientas (*function calling*).

El proyecto está diseñado para un uso personal: el usuario habla con Zodi de
forma natural, y este responde con voz, recuerda contexto entre sesiones y puede
abrir aplicaciones, consultar el clima, gestionar notas de Obsidian, controlar
Spotify, revisar Gmail o Calendar, enviar notificaciones al móvil o analizar una
imagen.

## Qué problema resuelve

Reúne en una sola aplicación de escritorio cuatro piezas que normalmente están
separadas:

1. **Interfaz conversacional manos libres** (voz + texto) con baja latencia.
2. **Contexto persistente** del usuario, sus tareas y preferencias.
3. **Ejecución de acciones** en el PC y en servicios de terceros.
4. **Entrada multimodal**, incluyendo capturas de pantalla y documentos.

La gracia no está en cada pieza por separado, sino en que el modelo puede
encadenarlas: el usuario dice «mira esta captura y apúntame la tarea en Obsidian»
y Zodi ve la imagen, entiende el contenido, crea la nota y responde hablando.

## Principios de diseño

| Principio | Cómo se refleja |
|---|---|
| **Tiempo real** | Sesión WebSocket persistente con Gemini Live, audio PCM sin archivos intermedios |
| **Bajo acoplamiento** | Todo lo que hace cosas es un plugin con una interfaz común |
| **Memoria local** | `data/memory.json` es la fuente de verdad del contexto del usuario |
| **Interfaz nativa** | PyQt6 con estilos QSS, bandeja del sistema y arrastrar y soltar |
| **Configuración por entorno** | Claves y rutas en `.env`; secretos fuera del repositorio |
| **Degradación elegante** | Los plugins opcionales comprueban si sus dependencias están disponibles |

## Capacidades actuales (v1.0.0)

### Conversación

- Voz bidireccional en tiempo real (16 kHz de entrada, 24 kHz de salida).
- Texto escrito desde la caja de mensajes.
- Detección automática de voz y *barge-in*: si el usuario habla mientras Zodi
  responde, la reproducción se corta de inmediato.
- Estados visibles en la UI: reposo, escuchando, pensando, hablando,
  desconectado.

### Entrada de archivos

- **Imágenes** (`.png`, `.jpg`, `.jpeg`, `.webp`): se comprimen y se envían
  dentro del mismo turno de la sesión Live, de modo que el modelo las ve al
  instante.
- **PDF**: se extrae el texto con `pypdf`.
- **Texto y código**: se detectan por extensión o MIME y se envían como texto.
- **Portapapeles**: `Ctrl+V` pega una imagen copiada.
- **Arrastrar y soltar** sobre la ventana.

### Acciones (plugins)

| Plugin | Ejemplos de lo que permite |
|---|---|
| `pc_control` | Abrir apps, abrir URLs, buscar en Google, silenciar audio, ejecutar PowerShell |
| `obsidian` | Crear, leer y buscar notas Markdown en el vault |
| `weather` | Clima actual de una ciudad |
| `memory` | Guardar recuerdos, tareas y entrenamientos |
| `spotify` | Reproducir, pausar, saltar y consultar la canción actual |
| `google_workspace` | Correos recientes de Gmail, eventos de Calendar |
| `mobile` | Notificaciones push, rutinas de gimnasio, acciones ADB |
| `vision` | Segunda lectura de la última imagen adjunta |

### Personalización

- Nombre del asistente y voz de Gemini desde el diálogo de ajustes.
- Ruta del vault de Obsidian.
- Estilos oscuros en `src/ui/styles.qss`.

## Stack tecnológico

| Capa | Tecnología | Uso en Zodi |
|---|---|---|
| Lenguaje | Python 3.13 | Todo el proyecto |
| Interfaz | PyQt6 | Ventana, diálogos, bandeja, eventos |
| Bucle de eventos | qasync | Integra asyncio con Qt en un solo hilo |
| IA en tiempo real | `google-genai` | Gemini Live API (WebSocket) |
| Audio | `sounddevice` + `numpy` | Captura y reproducción PCM |
| Imágenes | Pillow | Redimensionado y recompresión JPEG |
| PDF | pypdf | Extracción de texto |
| HTTP | `requests` | Clima, notificaciones móviles |
| Spotify | `spotipy` | Spotify Web API |
| Google | `google-api-python-client`, `google-auth-oauthlib` | Gmail y Calendar |
| Entorno | `python-dotenv` | Carga de `.env` |

## Qué no es Zodi

- **No es multiplataforma**: varias piezas son específicas de Windows
  (`ctypes.windll`, PowerShell, `start`, bandeja del sistema).
- **No funciona sin conexión**: la inteligencia y la voz dependen de Gemini.
- **No es un servidor**: es una app de escritorio de un solo proceso.
- **No tiene autenticación multiusuario**: la memoria es local y de un único
  perfil.
- **No incorpora tests automatizados** en la versión 1.0.0.

## Público de esta documentación

Está pensada para:

- Entender el proyecto a nivel funcional y técnico.
- Retomar el desarrollo después de un tiempo.
- Añadir plugins o modificar la interfaz sin romper el flujo Live.
- Diagnosticar problemas de audio, credenciales o herramientas.

Continúa en [02 · Estructura del proyecto](02-estructura-del-proyecto.md).
