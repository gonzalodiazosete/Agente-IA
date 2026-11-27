# 12 · Desarrollo de plugins

Esta guía explica cómo añadir una herramienta nueva a Zodi sin tocar el núcleo.

---

## Idea general

Un plugin es una clase que:

1. Hereda de `PluginBase`.
2. Declara un nombre y una descripción.
3. Expone un diccionario de funciones ejecutables.
4. Devuelve texto comprensible para el modelo.

No hay que registrar esquemas OpenAPI ni JSON manualmente: el SDK genera la
declaración a partir de los tipos y el docstring.

---

## Paso 1 · Crear la carpeta y el archivo

```
src/plugins/mi_plugin/
└── plugin.py
```

No hace falta `__init__.py`.

---

## Paso 2 · Escribir la clase

```python
from typing import Any, Callable, Dict, List

from src.core.plugin_base import PluginBase


class MiPlugin(PluginBase):
    """Plugin de ejemplo que saluda."""

    @property
    def name(self) -> str:
        return "mi_plugin"

    @property
    def description(self) -> str:
        return "Saluda al usuario con un mensaje personalizado."

    def saludar(self, nombre: str) -> str:
        """
        Devuelve un saludo para la persona indicada.

        Args:
            nombre: Nombre de la persona a saludar.
        """
        return f"Hola, {nombre}. Soy Zodi."

    def get_tools(self) -> List[Dict[str, Any]]:
        return []

    def get_executors(self) -> Dict[str, Callable[..., Any]]:
        return {"saludar": self.saludar}
```

---

## Paso 3 · Registrarlo en `main.py`

```python
from src.plugins.mi_plugin.plugin import MiPlugin

...

plugin_manager.register_plugin(MiPlugin())
```

Idealmente antes de crear `MainWindow` y, en cualquier caso, antes de
`gemini_client.connect()`.

---

## Paso 4 · Probar

1. Arrancar Zodi.
2. Pedir en el chat: «Saluda a Gonzalo».
3. Comprobar que aparece `*[Ejecutando herramienta: saludar...]*` y la respuesta.

Si no aparece, revisar:

- Que el plugin esté registrado.
- Que el nombre de la clave coincida con lo que espera el modelo.
- Que la sesión se haya abierto **después** del registro.

---

## Reglas para que el modelo use bien la herramienta

### Docstring claro

```python
def crear_evento(self, titulo: str, fecha_iso: str) -> str:
    """
    Crea un evento en el calendario.

    Args:
        titulo: Título breve del evento.
        fecha_iso: Fecha y hora en formato ISO 8601.
    """
```

La sección `Args:` es la que el SDK convierte en descripción de parámetros.

### Tipos simples

Usa `str`, `int`, `float`, `bool` y listas de tipos simples. Evita objetos
personalizados, `datetime` o `Path` como parámetros: el modelo envía JSON y la
conversión puede fallar.

### Nombres descriptivos

El nombre de la clave es el que ve el modelo. Es mejor
`calendar_create_event` que `cce`.

### Resultado legible

Devuelve una frase con el resultado, no un `dict` complejo:

```python
return f"Evento '{titulo}' creado para el {fecha_iso}."
```

El modelo va a leer ese texto y resumirlo al usuario.

### Errores como texto

```python
try:
    ...
except Exception as e:
    return f"No se pudo crear el evento: {e}"
```

Si devuelves un error legible, el modelo puede explicarlo. Si lanzas una
excepción, `PluginManager` la convierte en `{"error": ...}`, que también
funciona, pero pierdes el control del mensaje.

### Idempotencia y efectos secundarios

Piensa qué pasa si el modelo llama dos veces:

- ¿Se duplica la nota?
- ¿Se crea dos veces el evento?
- ¿Se envía dos veces la notificación?

Añade comprobaciones si el efecto es caro o visible.

---

## Plugins asíncronos

Si la operación tarda o usas un cliente `async`, declara el método como
`async def`:

```python
async def consultar(self, texto: str) -> str:
    """
    Consulta un servicio externo.

    Args:
        texto: Texto a consultar.
    """
    resultado = await self.cliente.consultar(texto)
    return resultado
```

`PluginManager` detecta corrutinas con `inspect.iscoroutinefunction` y las
espera. No hay que cambiar nada más.

---

## Acceso a la memoria

Si el plugin necesita leer o escribir la memoria, recibe el `MemoryManager` en el
constructor, como hace `MemoryPlugin`:

```python
class MiPlugin(PluginBase):
    def __init__(self, memory_manager: MemoryManager):
        self.memory_manager = memory_manager
```

Y regístralo con la instancia compartida:

```python
plugin_manager.register_plugin(MiPlugin(memory_manager))
```

---

## Variables de entorno

Si el plugin necesita configuración:

```python
import os

class MiPlugin(PluginBase):
    def __init__(self, token: str | None = None):
        self.token = token or os.getenv("MI_PLUGIN_TOKEN", "")
```

Ventajas de leer en el constructor:

- Falla pronto y de forma explícita.
- El plugin es independiente del resto.

Inconveniente: cambiar la variable requiere reiniciar la app.

Añade la variable a `.env.example` y documenta su función.

---

## Dependencias opcionales

Si el plugin usa una librería que puede no estar instalada:

```python
try:
    import mi_libreria
    DISPONIBLE = True
except ImportError:
    DISPONIBLE = False
```

Y en cada herramienta:

```python
if not DISPONIBLE:
    return "La integración no está disponible. Instala mi_libreria."
```

Así el plugin no rompe el arranque del resto de Zodi.

---

## Lista de comprobación

Antes de dar un plugin por terminado:

- [ ] Hereda de `PluginBase`.
- [ ] `name` es único y en minúsculas.
- [ ] Todos los métodos expuestos tienen type hints.
- [ ] Todos tienen docstring con `Args:`.
- [ ] Devuelven `str` legible.
- [ ] Capturan sus errores.
- [ ] Está registrado en `main.py`.
- [ ] Se ha probado por voz y por texto.
- [ ] Se ha documentado su configuración en `.env.example`.
- [ ] Se ha añadido una ficha en `docs/08-plugins/`.

---

## Depuración

### Ver qué herramientas ve Gemini

```python
tools = plugin_manager.get_gemini_tools()
print([t.__name__ for t in tools])
```

### Ver los ejecutores registrados

```python
print(plugin_manager.executors.keys())
```

### Forzar una llamada sin Gemini

```python
import asyncio
resultado = asyncio.run(
    plugin_manager.execute_tool_call("saludar", {"nombre": "Gonzalo"})
)
print(resultado)
```

### Errores frecuentes

| Error | Causa |
|---|---|
| `Herramienta 'X' no encontrada` | La clave no está en `executors` o el plugin no se registró |
| `TypeError: unexpected keyword argument` | El modelo envía un parámetro que la función no acepta |
| El modelo no llama a la herramienta | Nombre o docstring poco descriptivos, o sesión abierta antes del registro |
| `Error al ejecutar 'X'` | Excepción dentro del plugin |

---

## Ejemplo completo: plugin de hora

```python
# src/plugins/clock/plugin.py
from datetime import datetime
from typing import Any, Callable, Dict, List

from src.core.plugin_base import PluginBase


class ClockPlugin(PluginBase):
    """Plugin que informa de la fecha y hora local."""

    @property
    def name(self) -> str:
        return "clock"

    @property
    def description(self) -> str:
        return "Consulta la fecha y la hora actuales del sistema."

    def get_current_time(self) -> str:
        """
        Devuelve la fecha y hora local actual en formato legible.
        """
        ahora = datetime.now()
        return ahora.strftime("Son las %H:%M del %d/%m/%Y.")

    def get_tools(self) -> List[Dict[str, Any]]:
        return []

    def get_executors(self) -> Dict[str, Callable[..., Any]]:
        return {"get_current_time": self.get_current_time}
```

Registro:

```python
from src.plugins.clock.plugin import ClockPlugin

plugin_manager.register_plugin(ClockPlugin())
```

Con eso, el usuario puede preguntar «¿Qué hora es?» y el modelo llamará a
`get_current_time`.

---

## Ideas para futuros plugins

- Correo electrónico (IMAP).
- Recordatorios con notificaciones locales.
- Control de luces domóticas.
- Lectura de RSS o noticias.
- Ejecución de scripts del usuario con confirmación.
- Historial de conversaciones persistente.
- Traducción o resumen de documentos largos.

Continúa en [13 · Notas y limitaciones](13-notas-y-limitaciones.md).
