# 11 · Instalación y ejecución

## Requisitos

| Requisito | Detalle |
|---|---|
| Sistema operativo | Windows 10/11 (probado en Windows) |
| Python | 3.13 (los `__pycache__` del proyecto son `cpython-313`) |
| Micrófono y altavoces | Cualquier dispositivo predeterminado del sistema |
| Conexión a Internet | Obligatoria (Gemini Live) |
| Cuenta/API de Gemini | Clave `GEMINI_API_KEY` válida |

### Dependencias de Python

`requirements.txt`:

```
google-genai>=2.31.0
python-dotenv>=1.2.4
sounddevice>=0.5.6
numpy>=2.5.4
PyQt6>=6.11.0
qasync>=0.28.0
requests>=2.34.0
spotipy>=2.26.0
google-api-python-client>=2.201.0
google-auth-oauthlib>=1.5.0
pypdf>=6.0.0
Pillow>=10.0.0
```

`sounddevice` incluye PortAudio en los wheels de Windows. Si el micrófono no se
abre, revisa la entrada/salida predeterminada en la configuración de sonido de
Windows.

---

## Instalación paso a paso

### 1. Clonar el repositorio

```powershell
git clone <url-del-repositorio> Zodi
cd Zodi
```

### 2. Crear el entorno virtual

```powershell
python -m venv .venv
.venv\Scripts\activate
```

### 3. Instalar dependencias

```powershell
pip install -r requirements.txt
```

### 4. Configurar `.env`

Copiar `.env.example` a `.env` y rellenar al menos la clave de Gemini:

```powershell
Copy-Item .env.example .env
notepad .env
```

```env
GEMINI_API_KEY=tu_clave_de_gemini
```

Las demás variables son opcionales y solo hacen falta para sus plugins.

### 5. Ejecutar

```powershell
python main.py
```

O bien:

```powershell
.\launch.bat
```

`launch.bat` hace:

```bat
@echo off
cd C:\Users\gonza\Zodi
.venv\Scripts\python.exe main.py
pause
```

> La ruta está fijada a `C:\Users\gonza\Zodi`. Si el proyecto se mueve, hay que
> editar `launch.bat` o ejecutar `python main.py` desde la raíz.

---

## Primera ejecución

Al arrancar deberías ver:

1. La ventana con el título «{nombre} — Asistente IA».
2. Estado «● Desconectado».
3. Micrófono en OFF.
4. La consola mostrando posibles errores de conexión.

### Puesta a punto

| Paso | Acción |
|---|---|
| 1 | Comprobar que `GEMINI_API_KEY` es válida |
| 2 | Pulsar «🎤 Mic: ON» y conceder permiso de micrófono a Python si Windows lo pide |
| 3 | Decir «Hola» y comprobar que responde con voz |
| 4 | Probar el chat de texto |
| 5 | Abrir «⚙ Ajustes» y configurar nombre, voz y vault |
| 6 | Probar un adjunto (arrastrar una imagen o `Ctrl+V`) |
| 7 | Configurar las integraciones que se vayan a usar |

> El micrófono empieza silenciado a propósito. Si no se activa, Zodi no envía
> audio y el VAD no puede detectar nada.

---

## Estructura mínima en disco

Después de la primera ejecución:

```
Zodi/
├── .env                     # creado por el usuario
├── data/
│   └── memory.json          # creado automáticamente
├── config/
│   └── google_token.json    # opcional
└── .venv/                   # entorno virtual
```

`data/memory.json` se crea con el perfil por defecto (`Gonzalo`, Madrid) si no
existe. Conviene revisarlo y adaptarlo.

---

## Ejecución diaria

- `launch.bat` o `python main.py` desde la raíz.
- La ventana se puede cerrar con la X: se oculta a la bandeja.
- Para salir de verdad: clic derecho en el icono → «Salir».
- «Pausar Asistente (Modo Juego)» silencia el micrófono, pero no cierra la
  sesión ni libera la conexión.

---

## Solución de problemas

| Síntoma | Causa probable | Solución |
|---|---|---|
| «No se encontró la clave de API» | `.env` ausente o vacío | Crear `.env` con `GEMINI_API_KEY` |
| Error 404/403 del modelo | Clave sin acceso al modelo Live | Verificar el modelo en `main.py` y la disponibilidad en la cuenta |
| No responde a la voz | Micrófono en OFF o silenciado por el sistema | Activar el botón y revisar el dispositivo de entrada |
| No se oye la respuesta | Salida de audio incorrecta o volumen | Revisar dispositivo predeterminado y volumen |
| Zodi se interrumpe solo | Cancelación de eco o VAD sensible | Usar auriculares; ajustar sensibilidad en `gemini_live.py` |
| El tema oscuro no se aplica | Ejecución desde otra carpeta | Ejecutar desde la raíz o ajustar `qss_path` |
| Obsidian no encuentra la ruta | Variable no configurada o cambio sin reinicio | Configurar `.env` y reiniciar |
| Spotify no controla la reproducción | Sin dispositivo activo o cuenta no Premium | Abrir Spotify en algún dispositivo; usar Premium |
| Gmail/Calendar no conecta | Token ausente o caducado | Regenerar `config/google_token.json` |
| El móvil no recibe nada | Tópico distinto o app no suscrita | Comprobar `MOBILE_NTFY_TOPIC` y la suscripción |
| ADB falla | `adb` no está en PATH o móvil no conectado | Instalar platform-tools y activar depuración |
| Una herramienta devuelve error | Falta dependencia o credencial | Leer el mensaje que aparece en el chat |

### Dónde mirar los errores

- **Chat:** errores de conexión, archivos y herramientas.
- **Consola:** trazas de `GeminiLiveClient`, `MemoryManager`, `VisionPlugin` y
  `SpotifyPlugin`.
- **JSON:** `data/memory.json` para el estado persistente.

### Comprobar el entorno

```powershell
python --version
.venv\Scripts\python.exe -c "import PyQt6, sounddevice, google.genai; print('OK')"
```

### Regenerar la memoria

Con Zodi cerrado:

```powershell
Remove-Item data\memory.json
```

Al arrancar se crea de nuevo con los valores por defecto. **Se pierden tareas,
notas y entrenamientos.**

---

## Notas sobre el `launch.bat`

- Usa el Python del entorno virtual, no el global.
- `pause` mantiene la ventana abierta para leer errores.
- No activa el venv explícitamente; llama al ejecutable por ruta.
- No comprueba si existe `.venv` ni `main.py`.

Si se quiere un lanzador más robusto:

```bat
@echo off
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
    echo No se encontró el entorno virtual.
    pause
    exit /b 1
)
".venv\Scripts\python.exe" main.py
pause
```

Continúa en [12 · Desarrollo de plugins](12-desarrollo-de-plugins.md).
