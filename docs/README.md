# Documentación de Zodi

**Versión documentada:** 1.0.0  
**Plataforma:** Windows  
**Fecha de revisión:** 25 de octubre de 2026

Zodi es un asistente personal de escritorio con inteligencia artificial, pensado
al estilo de Jarvis: vive en el PC, escucha por micrófono, responde con voz,
entiende texto e imágenes, recuerda información del usuario y puede ejecutar
acciones reales en el ordenador y en servicios externos mediante plugins.

La aplicación combina una interfaz nativa de escritorio (PyQt6) con una sesión
bidireccional en tiempo real contra la **Gemini Live API**, usando audio PCM de
baja latencia, *function calling* y una memoria persistente en JSON.

---

## Índice de documentos

| Documento | Contenido |
|---|---|
| [01 · Visión general](01-vision-general.md) | Qué es Zodi, qué problema resuelve, capacidades y stack tecnológico |
| [02 · Estructura del proyecto](02-estructura-del-proyecto.md) | Árbol de carpetas y archivos, y responsabilidad de cada uno |
| [03 · Arquitectura y flujo](03-arquitectura-y-flujo.md) | Cómo encajan las piezas, arranque, conversación, herramientas, concurrencia |
| [04 · Núcleo](04-nucleo.md) | `GeminiLiveClient`, `MemoryManager`, `PluginManager` y `PluginBase` |
| [05 · Audio](05-audio.md) | Captura de micrófono, reproducción, buffering y barge-in |
| [06 · Interfaz de usuario](06-interfaz-de-usuario.md) | Ventana principal, adjuntos, ajustes, bandeja del sistema y estilos |
| [07 · Sistema de plugins](07-sistema-de-plugins.md) | Contrato de plugin, registro, exposición de herramientas y ejecución |
| [08 · Plugins](08-plugins/README.md) | Referencia detallada de los ocho plugins incluidos |
| [09 · Memoria y datos](09-memoria-y-datos.md) | Esquema de `memory.json`, prompt de sistema y persistencia |
| [10 · Configuración](10-configuracion.md) | Variables de entorno, `settings.json` y credenciales |
| [11 · Instalación y ejecución](11-instalacion-y-ejecucion.md) | Requisitos, puesta en marcha y solución de problemas |
| [12 · Desarrollo de plugins](12-desarrollo-de-plugins.md) | Guía práctica para crear un plugin nuevo |
| [13 · Notas y limitaciones](13-notas-y-limitaciones.md) | Comportamientos a tener en cuenta y deuda técnica conocida |

---

## Resumen en una frase

> Zodi escucha (o lee), piensa con Gemini, habla con voz natural y ejecuta
> herramientas locales o en la nube, apoyándose en una memoria persistente y en
> una UI de escritorio que puede quedar en segundo plano.

## Capacidades principales

- **Conversación por voz en tiempo real** con detección automática de actividad
  (VAD) e interrupción (*barge-in*) cuando el usuario vuelve a hablar.
- **Chat de texto** integrado en la ventana principal.
- **Entrada multimodal**: imágenes por arrastrar y soltar, selector de archivos
  o `Ctrl+V`; documentos de texto y PDF.
- **Memoria persistente** de perfil, tareas, notas y entrenamientos.
- **Ocho plugins**: control del PC, Obsidian, clima, memoria, Spotify, Google
  Workspace, móvil Android y visión.
- **Bandeja del sistema** con modo pausa para juegos.

## Convenciones de esta documentación

- Las rutas se indican desde la raíz del repositorio (`Zodi/`).
- Los nombres de clases, archivos y funciones se escriben en `formato código`.
- Los ejemplos de configuración no incluyen claves reales.
- Las observaciones sobre limitaciones están contrastadas con el código de la
  versión 1.0.0, no con intenciones futuras.
