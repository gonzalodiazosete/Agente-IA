# Plugin `google_workspace`

**Archivo:** `src/plugins/google_workspace/plugin.py`  
**Clase:** `GoogleWorkspacePlugin`  
**Categoría:** productividad

## Qué hace

Consulta Gmail y gestiona Google Calendar:

- Lista los correos más recientes de la bandeja de entrada.
- Lista los próximos eventos del calendario.
- Crea eventos nuevos.

## Configuración

### Token OAuth

El plugin espera un token en:

```
config/google_token.json
```

Debe ser un token de usuario autorizado con estos scopes:

```
https://www.googleapis.com/auth/gmail.readonly
https://www.googleapis.com/auth/calendar.events
```

### Dependencias opcionales

```python
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build
```

Si no están instaladas, el plugin arranca igualmente y todas las herramientas
devuelven un mensaje de que no está conectado.

### Carga de credenciales

```python
Credentials.from_authorized_user_file(self.token_path, self.SCOPES)
```

Se hace una sola vez en el constructor. No hay flujo interactivo de
autorización dentro de Zodi: el token debe existir previamente.

## Herramientas

### `gmail_recent_emails`

```python
gmail_recent_emails(max_results: int = 5) -> str
```

Lista los correos más recientes de la bandeja de entrada.

| Parámetro | Tipo | Descripción |
|---|---|---|
| `max_results` | `int` | Número de correos; por defecto 5 |

Flujo:

1. `users().messages().list(userId="me", maxResults=..., q="label:INBOX")`.
2. Para cada mensaje, `get(format="metadata")`.
3. Extrae `Subject` y `From` de las cabeceras y el `snippet`.
4. Devuelve un resumen por correo:

```
Correos recientes en Gmail:

• De: alguien@example.com
  Asunto: Hola
  Detalle: Primeros 120 caracteres...
```

Detalles:

- El snippet se trunca a **120 caracteres**.
- Si no hay mensajes: `"No tienes correos recientes en la bandeja de entrada."`
- Solo lectura: no marca como leído, no envía ni borra.

### `calendar_upcoming_events`

```python
calendar_upcoming_events(max_events: int = 5) -> str
```

Lista los próximos eventos del calendario principal.

| Parámetro | Tipo | Descripción |
|---|---|---|
| `max_events` | `int` | Número máximo de eventos; por defecto 5 |

Flujo:

- `timeMin` = ahora en UTC con formato ISO terminado en `Z`.
- `singleEvents=True`, `orderBy="startTime"`.
- Devuelve `start` (fecha u hora) y `summary`.

Ejemplo:

```
Próximos eventos en tu Google Calendar:
• 2026-10-26T18:00:00+01:00: Reunión de proyecto
```

### `calendar_create_event`

```python
calendar_create_event(
    summary: str,
    start_time_iso: str,
    duration_minutes: int = 60,
) -> str
```

Crea un evento en el calendario principal.

| Parámetro | Tipo | Descripción |
|---|---|---|
| `summary` | `str` | Título del evento |
| `start_time_iso` | `str` | Inicio en ISO 8601, sin zona (`2026-10-26T18:00:00`) |
| `duration_minutes` | `int` | Duración; por defecto 60 |

Detalles:

- Convierte con `datetime.fromisoformat`.
- Calcula el fin sumando la duración.
- Fija la zona horaria **`Europe/Madrid`** de forma explícita.
- Devuelve el enlace `htmlLink` del evento creado.

## Ejemplos de uso

- «¿Tengo correos nuevos?» → `gmail_recent_emails()`
- «¿Qué tengo mañana en el calendario?» → `calendar_upcoming_events()`
- «Apúntame una reunión el lunes a las 6» →
  `calendar_create_event("Reunión", "2026-10-26T18:00:00", 60)`

## Limitaciones

- Gmail es **solo lectura** y solo lista la bandeja de entrada.
- No hay búsqueda avanzada, etiquetas ni paginación.
- No se refresca el token de forma explícita: si `creds.valid` es `False`
  (token caducado), las herramientas rechazan la llamada hasta que se regenere
  el archivo.
- La zona horaria de los eventos nuevos está fijada a `Europe/Madrid`.
- `calendar.events` permite crear eventos, pero no se piden permisos para leer
  el calendario completo ni para modificarlo/borrarlo.
- El token no está en `.gitignore`; conviene no versionarlo.
- No hay recordatorios, invitados ni descripción en los eventos creados.
