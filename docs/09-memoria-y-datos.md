# 09 · Memoria y datos

Zodi mantiene su estado persistente en un único archivo JSON:
`data/memory.json`. No hay base de datos ni servidor: el archivo es la fuente de
verdad.

---

## Esquema

```json
{
  "user_profile": {
    "name": "Gonzalo",
    "location": {
      "city": "Madrid",
      "country": "Spain"
    },
    "preferences": {
      "language": "es",
      "music_genres": [],
      "communication_style": "conciso, natural y directo"
    }
  },
  "fitness_and_health": {
    "routines": {},
    "recent_logs": []
  },
  "tasks_and_goals": {
    "pending": [],
    "completed": []
  },
  "contextual_notes": [],
  "system_settings": {
    "assistant_name": "Jarvis",
    "voice_name": "Puck"
  }
}
```

### Campos

| Sección | Campo | Tipo | Uso |
|---|---|---|---|
| `user_profile` | `name` | `str` | Nombre mostrado y usado en el prompt |
| | `location.city` | `str` | Ciudad por defecto para el clima y el prompt |
| | `location.country` | `str` | País en el prompt |
| | `preferences.language` | `str` | Idioma declarado |
| | `preferences.music_genres` | `list` | Preferencias musicales (sin uso actual) |
| | `preferences.communication_style` | `str` | Estilo que se inyecta en el prompt |
| `fitness_and_health` | `routines` | `dict` | Rutinas (sin escritura actual) |
| | `recent_logs` | `list` | Entrenamientos registrados |
| `tasks_and_goals` | `pending` | `list` | Tareas con `task` y `created_at` |
| | `completed` | `list` | Tareas con `completed_at` |
| `contextual_notes` | — | `list` | Notas con `id`, `topic`, `fact`, `updated_at` |
| `system_settings` | `assistant_name` | `str` | Nombre del asistente |
| | `voice_name` | `str` | Voz prebuilt de Gemini |

### Ejemplo de tarea completada

```json
{
  "task": "Examen de Python (tema 2: bucles) el miércoles",
  "created_at": "2026-10-20T13:35:47.282504",
  "completed_at": "2026-10-21T20:07:46.444108"
}
```

### Ejemplo de entrenamiento

```json
{
  "activity": "Pecho y Tríceps",
  "details": "Press banca 4x8 a 80 kg",
  "timestamp": "2026-10-25T18:30:00.000000"
}
```

---

## Operaciones

| Operación | Método | Persiste |
|---|---|---|
| Guardar nota | `add_contextual_note(topic, fact)` | Sí |
| Añadir tarea | `add_task(task)` | Sí |
| Completar tarea | `complete_task(substring)` | Sí |
| Registrar entreno | `add_fitness_log(activity, details)` | Sí |
| Cambiar nombre | `set_assistant_name(name)` | Sí |
| Cambiar voz | `set_voice_name(voice)` | Sí |
| Guardar todo | `save()` | Sí |

No existen métodos para borrar notas, editar tareas o eliminar entrenamientos.
Para hacerlo hay que editar el JSON a mano (con Zodi cerrado).

---

## Carga y tolerancia a fallos

```python
self.data = self._load_memory()
```

1. Si el archivo no existe, se crea con la estructura por defecto.
2. Si existe, se parsea como JSON.
3. Si falta una **clave de primer nivel**, se añade con su valor por defecto.
4. Si el parseo falla, se imprime el error y se **sobrescribe** con la estructura
   por defecto.

> La fusión es superficial. Un `user_profile` existente pero incompleto no se
> completa automáticamente. Si se edita el JSON a mano, conviene mantener todas
> las claves.

---

## Inyección en el prompt

`build_system_instruction()` genera el texto que Gemini recibe como instrucción
de sistema. Incluye:

1. Identidad: «Eres {assistant_name}, el asistente personal … de {user_name}».
2. Estilo: `communication_style`.
3. Ubicación: ciudad y país.
4. Idioma principal: español (fijo).
5. Tareas pendientes, una por línea.
6. Notas contextuales con formato `- [tema]: hecho`.
7. Directrices de comportamiento:
   - Respuestas concisas y conversacionales para voz.
   - Usar herramientas para recordar preferencias, rutinas o tareas.
   - Puede actuar en el PC mediante herramientas.
   - Las imágenes viajan en el mismo mensaje y puede verlas directamente; usar
     `analyze_image` solo para una segunda lectura.
8. Árbol fijo del vault de Obsidian y regla de elegir la carpeta más específica.

El prompt se construye **al conectar**, no en cada mensaje. Los cambios en la
memoria durante una sesión no se reflejan en el prompt hasta la siguiente
conexión, aunque el modelo ya conoce lo que acaba de guardar porque lo hizo con
una herramienta.

---

## Privacidad

- `data/memory.json` contiene información personal y **está en `.gitignore`**.
- Se envía al modelo como parte del prompt: no es un dato estrictamente local.
- Los entrenamientos, tareas y notas se transmiten a Google en cada conexión.
- No hay cifrado ni control de acceso más allá de los permisos del sistema de
  archivos.

---

## Copias de seguridad

Al ser un único archivo, basta con copiarlo con Zodi cerrado:

```powershell
Copy-Item data\memory.json data\memory.backup.json
```

Para restaurar, se copia de vuelta y se arranca la aplicación.

---

## Diferencias entre `memory.json` y `settings.json`

| Archivo | ¿Lo lee el código? | Contenido |
|---|---|---|
| `data/memory.json` | Sí, `MemoryManager` | Estado real y persistente |
| `config/settings.json` | **No** | Configuración prevista (nombre, voz, modelo, audio, plugins) |

`config/settings.json` parece un remanente de una fase anterior o una intención
de configuración centralizada. En la versión 1.0.0, el modelo está fijado en
`main.py` (`gemini-3.8-live`), el audio en los constructores y los plugins se
registran todos. Ver [10 · Configuración](10-configuracion.md).

---

## Memoria de la conversación

Zodi **no guarda el historial del chat**. La sesión Live mantiene el contexto
mientras está abierta, pero:

- Al cerrar la aplicación se pierde.
- Al reconectar se empieza de cero (salvo el prompt de sistema).
- El `QTextEdit` solo muestra lo ocurrido en la sesión actual.

Si se quiere persistir una conversación, hoy habría que añadirlo explícitamente
(por ejemplo, guardando los mensajes en otro JSON o en Obsidian).

Continúa en [10 · Configuración](10-configuracion.md).
