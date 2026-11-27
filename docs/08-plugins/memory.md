# Plugin `memory`

**Archivo:** `src/plugins/memory/plugin.py`  
**Clase:** `MemoryPlugin`  
**Categoría:** memoria persistente

## Qué hace

Es el puente entre Gemini y `MemoryManager`. Permite que el modelo guarde
recuerdos, añada tareas, marque tareas como completadas y registre
entrenamientos, todo persistido en `data/memory.json`.

## Dependencias

Recibe una instancia de `MemoryManager` en el constructor:

```python
MemoryPlugin(memory_manager)
```

No usa variables de entorno.

## Herramientas

### `remember_note`

```python
remember_note(topic: str, fact: str) -> str
```

Guarda una nota contextual sobre el usuario.

| Parámetro | Tipo | Descripción |
|---|---|---|
| `topic` | `str` | Tema (`gym`, `preferencias`, `trabajo`, `familia`, `dieta`, …) |
| `fact` | `str` | Información concreta a recordar |

Se almacena en `contextual_notes` con:

```json
{
  "id": "1",
  "topic": "gym",
  "fact": "Entrena de lunes a viernes por la mañana",
  "updated_at": "2026-10-25T12:00:00"
}
```

Respuesta: `"Recuerdo guardado con éxito sobre [topic]: 'fact'."`

> El `id` es `len(notes) + 1`, así que puede repetirse si se borran notas
> manualmente del JSON.

### `add_todo_task`

```python
add_todo_task(task: str) -> str
```

Añade una tarea pendiente.

| Parámetro | Tipo | Descripción |
|---|---|---|
| `task` | `str` | Descripción de la tarea |

Se guarda en `tasks_and_goals.pending` con `task` y `created_at`.

### `complete_todo_task`

```python
complete_todo_task(task_name: str) -> str
```

Marca como completada la **primera** tarea pendiente cuyo texto contenga
`task_name`, sin distinguir mayúsculas.

| Parámetro | Tipo | Descripción |
|---|---|---|
| `task_name` | `str` | Nombre o fragmento de la tarea |

Al completarla:

1. Se elimina de `pending`.
2. Se añade `completed_at`.
3. Se mueve a `completed`.

Si no hay coincidencia, devuelve un mensaje indicándolo.

### `log_workout`

```python
log_workout(activity: str, details: str) -> str
```

Registra una actividad física.

| Parámetro | Tipo | Descripción |
|---|---|---|
| `activity` | `str` | Tipo de entreno (`Pecho y Tríceps`, `Correr 5km`, `Pierna`, …) |
| `details` | `str` | Series, pesos, duración o sensaciones |

Se guarda en `fitness_and_health.recent_logs` con `activity`, `details` y
`timestamp`.

## Persistencia

Cada herramienta llama a un método del `MemoryManager` que guarda el archivo
inmediatamente. No hay escritura diferida ni transacciones: si el proceso muere
a mitad de escritura, el JSON podría quedar corrupto (y en la siguiente carga se
reemplazaría por la estructura por defecto).

## Ejemplos de uso

- «Recuerda que me gusta el café sin azúcar» →
  `remember_note("preferencias", "Café sin azúcar")`
- «Apunta que tengo que estudiar PSP el jueves» →
  `add_todo_task("Estudiar PSP el jueves")`
- «Ya he hecho lo de PSP» → `complete_todo_task("PSP")`
- «He entrenado pecho: press banca 4x8 a 80 kg» →
  `log_workout("Pecho", "Press banca 4x8 a 80 kg")`

## Relación con el prompt

`MemoryManager.build_system_instruction()` inyecta las tareas pendientes y las
notas contextuales en cada nueva conexión. Por tanto:

- Un recuerdo guardado **no** aparece en la conversación actual como contexto
  nuevo automático; el modelo lo sabe porque acaba de llamar a la herramienta.
- En la siguiente conexión, sí estará en el prompt.

## Limitaciones

- No hay herramientas para consultar, editar o borrar recuerdos o tareas; solo
  añadir y completar.
- `complete_todo_task` usa coincidencia por subcadena y se queda con la primera,
  lo que puede completar la tarea equivocada si hay textos parecidos.
- No hay validación de duplicados: se puede guardar la misma nota o tarea varias
  veces.
- Los entrenamientos no se agregan ni se resumen; solo se acumulan.
- El perfil del usuario (nombre, ciudad, idioma) no es editable desde este
  plugin.
