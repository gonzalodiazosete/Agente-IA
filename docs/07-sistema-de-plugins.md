# 07 · Sistema de plugins

Los plugins son la forma que tiene Zodi de **hacer cosas**. El modelo decide qué
herramienta usar; el `PluginManager` la ejecuta en Python y devuelve el
resultado a la conversación.

---

## Contrato

Todo plugin hereda de `src.core.plugin_base.PluginBase` e implementa:

```python
class MiPlugin(PluginBase):
    @property
    def name(self) -> str:
        return "mi_plugin"

    @property
    def description(self) -> str:
        return "Qué hace el plugin."

    def get_tools(self) -> List[Dict[str, Any]]:
        return []

    def get_executors(self) -> Dict[str, Callable[..., Any]]:
        return {"mi_herramienta": self.mi_metodo}
```

### Qué se usa realmente

| Miembro | Estado |
|---|---|
| `name` | Clave de registro y de activación |
| `description` | Solo documental; hoy no se envía al modelo |
| `get_tools()` | Los ocho plugins devuelven `[]`; no se usa |
| `get_executors()` | **Es la fuente real de herramientas** |

El SDK `google-genai` genera la declaración de cada función a partir de:

- El nombre de la clave en `get_executors()`.
- Los **type hints** de los parámetros.
- El **docstring**, especialmente la sección `Args:`.
- El tipo de retorno (normalmente `str`).

Por eso es importante mantener firmas limpias y documentadas; de ahí sale lo que
el modelo sabe sobre cómo llamar a la herramienta.

---

## Registro

En `main.py`, tras crear el gestor:

```python
plugin_manager.register_plugin(MemoryPlugin(memory_manager))
plugin_manager.register_plugin(PCControlPlugin())
plugin_manager.register_plugin(ObsidianPlugin())
plugin_manager.register_plugin(WeatherPlugin())
plugin_manager.register_plugin(SpotifyPlugin())
plugin_manager.register_plugin(GoogleWorkspacePlugin())
plugin_manager.register_plugin(MobilePlugin())
plugin_manager.register_plugin(VisionPlugin())
```

`register_plugin` hace tres cosas:

1. Guarda la instancia en `plugins[name]`.
2. Añade `name` a `active_plugins`.
3. Recorre `get_executors()` y guarda cada función en `executors[clave]`.

Los plugins se construyen **después** de `load_dotenv()`, así que leen las
variables de entorno correctamente.

---

## Exposición a Gemini

`PluginManager.get_gemini_tools()` devuelve una lista con las funciones Python de
los plugins activos:

```python
[plugin.get_executors()[nombre] for nombre in active_plugins ...]
```

Esa lista se pasa a `LiveConnectConfig(tools=...)` al conectar. Consecuencia
importante: **las herramientas se fijan al abrir la sesión**. Activar o
desactivar un plugin en caliente no cambia lo que el modelo ve hasta que se
vuelva a conectar.

---

## Ejecución

Cuando Gemini envía un `tool_call`:

```python
result = await plugin_manager.execute_tool_call(func_name, func_args)
```

`execute_tool_call`:

1. Busca `name` en `executors`.
2. Si no existe, devuelve `{"error": "Herramienta 'X' no encontrada."}`.
3. Si es corrutina, la espera; si no, la llama directamente.
4. Captura cualquier excepción y devuelve `{"error": "Error al ejecutar 'X': ..."}`.

El resultado se envía de vuelta con:

```python
types.FunctionResponse(
    name=func_name,
    id=call_id,
    response={"result": result},
)
```

El modelo recibe el valor dentro de `result` y lo usa para responder al usuario.
Por eso las herramientas devuelven **texto legible**, no objetos complejos: es
lo que el modelo va a leer.

---

## Convenciones de nombres

| Plugin | Prefijo de herramientas | Ejemplo |
|---|---|---|
| `pc_control` | sin prefijo | `open_application` |
| `obsidian` | sin prefijo | `create_note` |
| `weather` | sin prefijo | `get_weather` |
| `memory` | sin prefijo | `remember_note` |
| `spotify` | `spotify_` | `spotify_play` |
| `google_workspace` | `gmail_` / `calendar_` | `gmail_recent_emails` |
| `mobile` | sin prefijo | `send_mobile_notification` |
| `vision` | sin prefijo | `analyze_image` |

No hay validación de colisiones: si dos plugins registran la misma clave, el
último registrado sobrescribe al anterior en `executors`.

---

## Herramientas síncronas y asíncronas

La mayoría son síncronas porque hacen operaciones rápidas o bloqueantes cortas
(`requests` con timeout, subprocess con timeout, lectura de archivos).

Solo `VisionPlugin.analyze_image` es `async`, porque usa el cliente asíncrono de
`google-genai`.

El gestor soporta ambas sin que el plugin tenga que declarar nada especial.

---

## Activación y desactivación

```python
plugin_manager.enable_plugin("weather")
plugin_manager.disable_plugin("weather")
```

- `enable_plugin` añade el nombre a `active_plugins`.
- `disable_plugin` lo quita.

Pero los ejecutores permanecen en `executors`, así que una llamada directa por
nombre sigue funcionando. Para un desactivado real habría que:

- Filtrar `executors` al desactivar, o
- Comprobar en `execute_tool_call` que el plugin de origen está activo.

En la versión 1.0.0 no hay interfaz de usuario para activar/desactivar plugins;
todos se registran activos al arrancar.

---

## Manejo de dependencias opcionales

Los plugins que dependen de librerías o credenciales externas no rompen el
arranque:

| Plugin | Comprobación |
|---|---|
| `spotify` | `try: import spotipy` y credenciales presentes |
| `google_workspace` | `try: import google...` y token existente |
| `weather` | Clave opcional; si falta, usa wttr.in |
| `obsidian` | Comprueba que la ruta exista en cada llamada |
| `vision` | La clave se comprueba al crear el cliente |
| `mobile` | ntfy funciona sin registro; Tasker/ADB son opcionales |

Si falta algo, la herramienta devuelve un mensaje de error explicativo que el
modelo puede transmitir al usuario.

---

## Seguridad

Las herramientas se ejecutan **sin confirmación del usuario**. El modelo puede
llamar a `execute_command` con PowerShell arbitrario o a `open_application` con
un nombre que acabe en la shell. En un asistente personal esto es cómodo, pero
implica que:

- La clave de Gemini y el contexto del usuario deben tratarse como confianza
  alta.
- Cualquier contenido que entre en el prompt (correos, notas, páginas abiertas)
  puede intentar inducir una llamada a herramientas (*prompt injection*).
- No hay lista blanca de comandos ni sandbox.

Ver [13 · Notas y limitaciones](13-notas-y-limitaciones.md) para el detalle.

---

## Resumen del ciclo de vida

```
definición de la clase
        │
        ▼
instanciación en main.py
        │
        ▼
register_plugin() ──► plugins + active_plugins + executors
        │
        ▼
connect() ──► get_gemini_tools() ──► declaraciones en la sesión Live
        │
        ▼
tool_call del modelo
        │
        ▼
execute_tool_call() ──► función Python
        │
        ▼
send_tool_response() ──► el modelo continúa la conversación
```

Continúa en [08 · Plugins](08-plugins/README.md).
