# Plugin `mobile`

**Archivo:** `src/plugins/mobile/plugin.py`  
**Clase:** `MobilePlugin`  
**Categoría:** integración con Android

## Qué hace

Comunica Zodi con el teléfono móvil mediante tres vías independientes:

1. **ntfy.sh** — notificaciones push gratuitas, sin registro.
2. **Webhook HTTP** — para Tasker, Automate o Join.
3. **ADB** — comandos directos si el móvil está conectado por USB o Wi-Fi.

También incluye un atajo para enviar la rutina de gimnasio al teléfono.

## Configuración

| Variable | Obligatoria | Por defecto | Descripción |
|---|---|---|---|
| `MOBILE_NTFY_TOPIC` | No | `zodi_gonzalo_alerts` | Tópico de ntfy.sh |
| `TASKER_WEBHOOK_URL` | No | vacío | URL del webhook local |

Las dos variables existen en el código, pero **no aparecen en `.env.example`**.

### ntfy

Para recibir las notificaciones hay que instalar la app **ntfy** en Android y
suscribirse al mismo tópico configurado. El envío es un `POST` a:

```
https://ntfy.sh/{topic}
```

con cabeceras `Title` y `Priority`.

> El título se codifica primero a UTF-8 y luego se decodifica como Latin-1
> ignorando errores, porque las cabeceras HTTP no admiten UTF-8 directo. Los
> emojis del título pueden perderse.

### Tasker

Si ntfy falla y hay `TASKER_WEBHOOK_URL`, se envía un JSON:

```json
{
  "title": "...",
  "message": "...",
  "priority": "..."
}
```

### ADB

Requiere `adb` en el `PATH` y depuración USB activada (o ADB por Wi-Fi).
Timeout de 5 segundos por comando.

## Herramientas

### `send_mobile_notification`

```python
send_mobile_notification(
    title: str,
    message: str,
    priority: str = "default",
) -> str
```

| Parámetro | Tipo | Descripción |
|---|---|---|
| `title` | `str` | Título de la notificación |
| `message` | `str` | Cuerpo del mensaje |
| `priority` | `str` | `low`, `default`, `high` o `urgent` |

Comportamiento:

1. Intenta ntfy.sh.
2. Si falla y hay webhook, intenta Tasker.
3. Si todo falla, devuelve un mensaje de error.

### `send_gym_routine_to_phone`

```python
send_gym_routine_to_phone(routine_name: str, exercises: str) -> str
```

Envía una rutina formateada con prioridad `high`.

| Parámetro | Tipo | Descripción |
|---|---|---|
| `routine_name` | `str` | Nombre de la rutina (`Empuje`, `Pierna`, …) |
| `exercises` | `str` | Lista de ejercicios, series y repeticiones |

El cuerpo del mensaje está escrito a mano:

```
¡A entrenar, Gonzalo!

{exercises}

Enviado por Jarvis.
```

> El nombre del usuario y el del asistente están fijados en el texto. Si se
> cambian en ajustes, este mensaje sigue diciendo «Gonzalo» y «Jarvis».

### `mobile_adb_action`

```python
mobile_adb_action(action_type: str, param: str = "") -> str
```

Ejecuta una acción en el dispositivo conectado por ADB.

| `action_type` | `param` | Comando |
|---|---|---|
| `open_app` | Paquete de la app | `adb shell monkey -p {param} -c android.intent.category.LAUNCHER 1` |
| `volume_up` | — | `adb shell input keyevent 24` |
| `volume_down` | — | `adb shell input keyevent 25` |

Cualquier otro valor devuelve `"Acción ADB no reconocida: ..."`.

> El docstring menciona `keyevent`, pero esa acción **no está implementada**. Solo
> existen las tres de la tabla.

Ejemplo de paquete: `com.spotify.music`.

## Ejemplos de uso

- «Mándame una notificación con la lista de la compra» →
  `send_mobile_notification(...)`
- «Pásame la rutina de pierna al móvil» →
  `send_gym_routine_to_phone("Pierna", "...")`
- «Abre Spotify en el móvil» → `mobile_adb_action("open_app", "com.spotify.music")`
- «Sube el volumen del teléfono» → `mobile_adb_action("volume_up")`

## Limitaciones

- ntfy.sh es un servicio público: cualquiera que conozca el tópico puede leer
  los mensajes. No se usa autenticación ni tópico aleatorio por defecto.
- No hay confirmación de que la notificación se haya mostrado en el móvil.
- Si ntfy responde 200, no se intenta Tasker aunque el móvil no esté suscrito.
- ADB solo funciona con el móvil conectado y depurado.
- Los nombres de usuario y asistente están hardcodeados en la rutina de gym.
- No hay integración de ida (el móvil no puede enviar órdenes a Zodi).
- No se consulta el estado del dispositivo (batería, notificaciones, etc.).
