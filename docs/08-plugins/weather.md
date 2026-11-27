# Plugin `weather`

**Archivo:** `src/plugins/weather/plugin.py`  
**Clase:** `WeatherPlugin`  
**Categoría:** información externa

## Qué hace

Consulta el clima actual de una ciudad. Tiene dos proveedores:

1. **OpenWeatherMap**, si hay clave configurada (datos más completos).
2. **wttr.in**, como respaldo gratuito sin clave.

## Configuración

| Variable | Obligatoria | Descripción |
|---|---|---|
| `OPENWEATHER_API_KEY` | No | Si existe, se usa OpenWeatherMap |

Sin clave, el plugin sigue funcionando con wttr.in.

## Herramienta

### `get_weather`

```python
get_weather(city: str = "Madrid") -> str
```

| Parámetro | Tipo | Descripción |
|---|---|---|
| `city` | `str` | Nombre de la ciudad; por defecto `Madrid` |

### Con OpenWeatherMap

Petición:

```
https://api.openweathermap.org/data/2.5/weather
  ?q={city}
  &appid={key}
  &units=metric
  &lang=es
```

Respuesta al modelo:

```
El clima en {city} es {descripción}. Temperatura actual: {temp}°C
(sensación térmica {feels}°C). Humedad: {humidity}%.
```

Timeout: **5 segundos**.

Si el código HTTP no es 200, devuelve:

```
No se pudo obtener el clima para {city} (código {status}).
```

Si hay excepción de red:

```
Error conectando a OpenWeatherMap: ...
```

### Fallback con wttr.in

```
https://wttr.in/{city}?format=3&lang=es
```

Devuelve `Clima en ...` con el texto plano del servicio. Si falla, el mensaje
final es:

```
Información del clima para {city} no disponible actualmente.
```

## Detalles

- No se cachean resultados: cada pregunta hace una petición.
- No se valida ni se escapa el nombre de la ciudad más allá de la URL.
- No se consulta la ubicación del usuario automáticamente; el modelo debe pasar
  la ciudad (normalmente la del perfil).
- La unidad es siempre métrica (grados Celsius).
- El idioma de la descripción es español cuando el proveedor lo soporta.
- `Optional` se importa y se usa en el constructor.

## Ejemplos de uso

- «¿Qué tiempo hace en Madrid?» → `get_weather("Madrid")`
- «¿Va a hacer frío hoy?» → el modelo puede usar la ciudad del perfil
- «Clima en Tokio» → `get_weather("Tokio")`

## Limitaciones

- Solo clima **actual**, no pronóstico.
- Sin clave, la información de wttr.in es más escueta.
- Si OpenWeatherMap devuelve error (ciudad inexistente, clave inválida), **no**
  intenta el fallback; devuelve el error directamente.
- No hay control de unidades imperiales.
