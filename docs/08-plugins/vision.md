# Plugin `vision`

**Archivo:** `src/plugins/vision/plugin.py`  
**Clase:** `VisionPlugin`  
**Categoría:** multimodal

## Qué hace

Permite a Zodi trabajar con imágenes. Tiene dos responsabilidades:

1. **Preparar** la imagen antes de enviarla: redimensionar, corregir orientación
   y recomprimir en JPEG.
2. **Analizar** la última imagen adjunta mediante la herramienta
   `analyze_image`.

El camino principal **no** es esta herramienta: cuando el usuario adjunta una
imagen, `MainWindow` la envía dentro del mismo turno de la sesión Live. El modelo
la ve directamente. `analyze_image` queda como segunda lectura (por ejemplo,
releer un texto pequeño) o para pedir un análisis independiente.

## Configuración

| Variable | Obligatoria | Por defecto | Descripción |
|---|---|---|---|
| `GEMINI_API_KEY` | Sí | — | Clave usada por el cliente de análisis |
| `VISION_MODEL` | No | `gemini-3.1-flash-lite` | Modelo principal |

## Compresión

### Constantes

| Constante | Valor | Efecto |
|---|---|---|
| `MAX_IMAGE_SIDE` | 1280 px | Lado máximo; mantiene proporción |
| `JPEG_QUALITY` | 85 | Calidad de recompresión |
| `DEFAULT_TIMEOUT_MS` | 30 000 ms | Timeout del cliente de análisis |
| `MIN_TIMEOUT_MS` | 10 000 ms | Mínimo aceptado por la API |

### `prepare_image(image_bytes, mime_type)`

1. Abre la imagen con Pillow desde memoria.
2. Aplica `ImageOps.exif_transpose` para respetar la orientación de las fotos.
3. Si hay transparencia (`RGBA`, `LA`, `P`), la aplana sobre fondo blanco.
4. Convierte a `RGB` si hace falta.
5. Si el lado mayor supera 1280 px, redimensiona con interpolación bilineal.
6. Guarda como JPEG calidad 85.
7. Si el JPEG resultante **no es más pequeño** que el original, conserva el
   original.

Retorna `(bytes, mime_type)`.

Ejemplo práctico: una captura de 12 MB puede llegar a la API como ~600 KB.

### `set_last_image(image_bytes, mime_type)`

- Llama a `prepare_image`.
- Guarda los bytes y el MIME preparados.
- Calcula un `sha1` para la caché.
- Invalida la caché de respuesta.
- Devuelve `(bytes, mime_type)` para que la UI envíe exactamente la misma
  versión que se guarda.

## Herramienta

### `analyze_image`

```python
async def analyze_image(question: str) -> str
```

| Parámetro | Tipo | Descripción |
|---|---|---|
| `question` | `str` | Pregunta o instrucción sobre la imagen |

Comportamiento:

1. Si no hay imagen guardada: `"No hay ninguna imagen adjuntada."`
2. Si la pregunta está vacía, usa `"Describe detalladamente lo que se ve en
   esta imagen."`
3. Comprueba la caché `(sha1 de la imagen, pregunta)`.
4. Construye la cadena de modelos.
5. Para cada modelo no enfriado, llama a `client.aio.models.generate_content`
   con la imagen y el prompt.
6. Devuelve el texto de la primera respuesta válida.
7. Si falla, registra el motivo y prueba el siguiente.
8. Si todos fallan, devuelve `"No se pudo analizar la imagen: ..."`.

## Cadena de modelos

```python
DEFAULT_MODEL = "gemini-3.1-flash-lite"
FALLBACK_MODELS = (
    "gemini-3.6-flash",
    "gemini-3.5-flash-lite",
    "gemini-flash-lite-latest",
)
```

El orden y los tiempos están medidos por el autor contra su clave. El modelo
elegido va primero y los fallbacks detrás, sin duplicados.

## Enfriamiento (*cooldown*)

Un modelo que falla no se reintenta en cada llamada:

| Error | Tiempo apartado |
|---|---|
| Cuota (`429`, `RESOURCE_EXHAUSTED`) | 5 minutos |
| No disponible / desaparecido (`404`, `403`, permisos, *not found*) | 6 horas |
| Sin respuesta (`503`, `504`, *unavailable*, *deadline_exceeded*) | 30 minutos |

Si **todos** los modelos están en enfriamiento, se prueban igualmente: negarse a
responder nunca es mejor que intentar.

## Cliente reutilizado

```python
self._client = genai.Client(
    api_key=key,
    http_options=types.HttpOptions(
        api_version="v1beta",
        timeout=self.timeout_ms,
    ),
)
```

- Un solo cliente para toda la vida del plugin.
- `api_version="v1beta"` porque el análisis REST estándar vive ahí.
- Timeout explícito.
- `close()` existe para cerrar el cliente, pero **no se llama** desde ningún
  sitio.

## Caché

La clave es `(sha1 de la imagen preparada, prompt)`. Si se repite exactamente la
misma pregunta sobre la misma imagen, se devuelve la respuesta anterior sin
llamar a la API. Adjuntar una imagen nueva invalida la caché.

## Flujo completo de una imagen

```
Usuario adjunta imagen
      │
      ▼
MainWindow.attach_image
      │
      ▼
VisionPlugin.set_last_image ──► prepare_image (Pillow)
      │                              │
      │◄──── bytes JPEG + mime ──────┘
      ▼
GeminiLiveClient.send_text_message(texto, imagen)
      │
      └── send_client_content(parts=[imagen, texto], turn_complete=True)
                    │
                    ▼
          El modelo responde viendo la imagen

Opcional, si el modelo necesita otra lectura:
      analyze_image(pregunta) ──► REST a Gemini con la imagen guardada
```

## Ejemplos de uso

- «¿Qué pone en esta captura?» → el modelo ya ve la imagen; no hace falta
  herramienta.
- «Vuelve a leer el código de la esquina inferior» → `analyze_image(...)`
- «¿Qué diferencia hay entre estas dos imágenes?» → la segunda adjunta sustituye
  a la primera en `_image_bytes`; `analyze_image` solo ve la última.

## Limitaciones

- Solo se guarda **la última** imagen. No hay historial.
- `analyze_image` no recibe la imagen como argumento: siempre usa la guardada.
- El texto de la respuesta no se transmite por voz si se obtiene por REST; se
  añade al chat como resultado de herramienta y el modelo decide qué decir.
- El cliente no se cierra explícitamente.
- Si la imagen original pesa menos que el JPEG generado, se envía el original
  (puede ser PNG grande en casos raros).
- No hay OCR dedicado ni detección de objetos; todo depende del modelo.
