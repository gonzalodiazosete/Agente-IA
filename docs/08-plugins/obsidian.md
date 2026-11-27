# Plugin `obsidian`

**Archivo:** `src/plugins/obsidian/plugin.py`  
**Clase:** `ObsidianPlugin`  
**Categoría:** notas y conocimiento personal

## Qué hace

Lee, crea y busca notas Markdown dentro de un **vault de Obsidian**. Es la vía
por la que Zodi puede dejar constancia de apuntes, tareas o información que el
usuario quiera conservar fuera del JSON de memoria.

## Configuración

| Variable | Obligatoria | Descripción |
|---|---|---|
| `OBSIDIAN_VAULT_PATH` | Sí, para usar el plugin | Ruta absoluta a la carpeta del vault |

La ruta se resuelve en el constructor:

```python
self.vault_path = vault_path or os.getenv("OBSIDIAN_VAULT_PATH", "")
```

Si no hay ruta o no existe, cada herramienta devuelve un error explicativo.

> El diálogo de ajustes permite escribir la ruta, pero solo la asigna a
> `os.environ` del proceso actual. El plugin ya se ha construido con el valor
> anterior, así que **hay que reiniciar Zodi** para que la use.

## Herramientas

### `create_note`

```python
create_note(title: str, content: str, folder: str = "") -> str
```

Crea una nota Markdown nueva.

| Parámetro | Tipo | Descripción |
|---|---|---|
| `title` | `str` | Título sin `.md` |
| `content` | `str` | Cuerpo en Markdown |
| `folder` | `str` | Carpeta relativa dentro del vault; vacío = raíz |

Comportamiento:

1. Construye `vault_path/folder` y crea los directorios necesarios.
2. Escribe `title.md` con este formato:

```markdown
# {title}
*Creada el 2026-10-25 12:00*

{content}
```

3. Devuelve un mensaje de éxito con la carpeta usada.

> Si la nota ya existe, **se sobrescribe sin avisar**. No hay comprobación de
> duplicados ni de confirmación.

### `read_note`

```python
read_note(title: str) -> str
```

Busca una nota por nombre en todo el vault (raíz y subcarpetas) y devuelve su
contenido.

| Parámetro | Tipo | Descripción |
|---|---|---|
| `title` | `str` | Nombre o título de la nota |

Detalles:

- Añade `.md` si no lo lleva.
- Recorre el vault con `os.walk`.
- Devuelve la **primera coincidencia**.
- El contenido se trunca a **2000 caracteres**.
- Si no la encuentra: `"Nota 'X' no encontrada en el vault."`

### `search_notes`

```python
search_notes(query: str) -> str
```

Busca un texto en el contenido de todas las notas `.md` del vault.

| Parámetro | Tipo | Descripción |
|---|---|---|
| `query` | `str` | Palabra o frase a buscar |

Detalles:

- La comparación no distingue mayúsculas/minúsculas.
- Devuelve hasta **10 nombres de archivo**.
- No devuelve fragmentos de contexto ni rutas completas.
- Si no hay coincidencias: `"No se encontraron notas con el texto 'X'."`

## Estructura del vault en el prompt

`MemoryManager.build_system_instruction()` incluye un árbol fijo para indicar al
modelo dónde guardar cada tipo de nota:

```
Gonzalo/DAM/1º
Gonzalo/DAM/2º/Acceso a Datos
Gonzalo/DAM/2º/Desarrollo de Interfaces
Gonzalo/DAM/2º/PMDM
Gonzalo/DAM/2º/PSP
Gonzalo/DAM/2º/Python
Gonzalo/DAM/2º/Glosario
Gonzalo/Diario
Gonzalo/Pokemon
Gonzalo/Proyectos/Asistente Personal
Gonzalo/Proyectos/GYM_APP
```

La instrucción pide usar siempre la carpeta más específica. Este árbol **no se
descubre del vault**: si cambia la estructura real, hay que editar el prompt.

## Ejemplos de uso

- «Crea una nota en Python con los apuntes de hoy» →
  `create_note("Bucles", "...", "Gonzalo/DAM/2º/Python")`
- «¿Qué apuntes tengo de PSP?» → `search_notes("PSP")`
- «Léeme la nota de PMDM» → `read_note("PMDM")`

## Limitaciones

- No hay herramienta para **editar** una nota existente: solo crear (con
  sobrescritura), leer y buscar.
- No hay borrado.
- No se actualiza el índice de Obsidian ni se respetan enlaces internos.
- La lectura está limitada a 2000 caracteres, lo que puede cortar notas largas
  sin avisar.
- La búsqueda devuelve nombres, no contenido, y no indica en qué carpeta están.
- El vault debe ser accesible por ruta local; no soporta Obsidian Sync ni URLs.
- `Optional` se importa y se usa solo en el constructor.
