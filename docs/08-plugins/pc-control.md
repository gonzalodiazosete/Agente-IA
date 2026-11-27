# Plugin `pc_control`

**Archivo:** `src/plugins/pc_control/plugin.py`  
**Clase:** `PCControlPlugin`  
**Categoría:** control del sistema operativo  
**Plataforma:** Windows

## Qué hace

Permite a Zodi interactuar con el escritorio de Windows: abrir aplicaciones,
abrir URLs, buscar en Google, silenciar el audio del sistema y ejecutar comandos
de PowerShell.

Es el plugin con más impacto real sobre el equipo, y también el que más cuidado
requiere desde el punto de vista de seguridad.

## Dependencias

Solo biblioteca estándar:

- `subprocess`
- `os`
- `ctypes`
- `webbrowser`
- `urllib.parse`

No usa variables de entorno.

## Herramientas

### `open_application`

```python
open_application(app_name: str) -> str
```

Abre una aplicación por nombre usando `start` de Windows.

| Parámetro | Tipo | Descripción |
|---|---|---|
| `app_name` | `str` | Ejecutable o nombre de app (`notepad`, `calc`, `chrome`, `code`, …) |

Ejemplo de retorno: `"Aplicación 'notepad' iniciada correctamente."`

Implementación:

```python
subprocess.Popen(f"start {app_name}", shell=True)
```

> Usa `shell=True` con interpolación directa del texto que genera el modelo. Un
> nombre malicioso podría ejecutar comandos adicionales. Es el punto más
> delicado de todo el plugin.

### `set_volume_mute`

```python
set_volume_mute(mute: bool) -> str
```

Envía a Windows el comando de silencio mediante `WM_APPCOMMAND` y
`APPCOMMAND_VOLUME_MUTE` a `HWND_BROADCAST`.

| Parámetro | Tipo | Descripción |
|---|---|---|
| `mute` | `bool` | `True` para silenciar, `False` para activar |

> **Comportamiento real:** Windows recibe un **toggle** de silencio. El valor de
> `mute` solo se usa para redactar el mensaje de respuesta; no garantiza que el
> estado final coincida con lo pedido. Llamarlo dos veces con `True` alterna
> entre silenciado y no silenciado.

### `execute_command`

```python
execute_command(command: str) -> str
```

Ejecuta un comando en PowerShell y devuelve la salida.

| Parámetro | Tipo | Descripción |
|---|---|---|
| `command` | `str` | Comando a ejecutar |

Detalles:

- `subprocess.run(["powershell", "-Command", command], capture_output=True,
  text=True, timeout=10)`.
- Si el código de salida es 0 devuelve `stdout`; si no, `stderr`.
- La salida se **trunca a 500 caracteres**.
- Timeout de 10 segundos.
- No hay lista blanca ni confirmación.

### `open_url`

```python
open_url(url: str) -> str
```

Abre una URL en el navegador predeterminado.

| Parámetro | Tipo | Descripción |
|---|---|---|
| `url` | `str` | Dirección web |

Si la URL no empieza por `http://` o `https://`, se le añade `https://`.

### `search_google`

```python
search_google(query: str) -> str
```

Codifica la consulta y abre `https://www.google.com/search?q=...` en el
navegador.

| Parámetro | Tipo | Descripción |
|---|---|---|
| `query` | `str` | Texto a buscar |

## Ejemplos de uso conversacional

- «Abre Spotify» → `open_application("spotify")`
- «Busca recetas de pollo» → `search_google("recetas de pollo")`
- «Silencia el equipo» → `set_volume_mute(True)`
- «¿Cuánto espacio libre queda?» → `execute_command("Get-PSDrive C")`
- «Abre el canal de YouTube» → `open_url("youtube.com")`

## Limitaciones

- Solo Windows.
- `open_application` depende de que el nombre sea reconocido por `start` o esté
  en el `PATH`.
- No hay verificación de que la aplicación se haya abierto realmente.
- `set_volume_mute` es un toggle, no un estado absoluto.
- `execute_command` no devuelve el código de salida ni limita el comando más
  allá del timeout.
- No hay confirmación del usuario antes de ejecutar acciones destructivas.
- `os` se importa pero no se usa.

## Relación con el prompt

El prompt de sistema indica que Zodi puede realizar acciones en el PC cuando las
herramientas estén disponibles. No hay instrucciones específicas sobre pedir
confirmación, así que el modelo puede actuar de forma directa.
