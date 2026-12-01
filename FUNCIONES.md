# JARVIS: guía de uso

Asistente de voz en español para Windows. Base: [Daxton AI](https://github.com/Tech-Cowboy/jarvis) (voz y herramientas) más [Windows-Use](https://github.com/Jeomon/Windows-Use) (control del escritorio), adaptado a Windows y al español.

## Cómo hablarle

| Qué quieres | Cómo |
|---|---|
| Activarlo | Di **"Jarvis"** o **"Hey Jarvis"**. Puedes decir la orden seguida ("Jarvis, abre Codex") o esperar el **pitido** y luego hablar. |
| Silenciarlo (no escucha ni habla) | **Ctrl+Alt+J**, el botón MUTE del panel, o di "Jarvis, deja de escuchar". Suena **un pitido**. |
| Reactivarlo | **Ctrl+Alt+J** o el botón MUTE. Suenan **dos pitidos**. |
| Hablarle sin decir "Jarvis" | En el panel, **mantén presionada la barra espaciadora** mientras hablas y suéltala al terminar (corta justo al soltar). Un toque corto también sirve: escucha hasta que te quedes en silencio. Si Jarvis está hablando, la barra lo calla y te escucha. |
| Callarlo mientras habla | **Ctrl+Alt+K**, o Esc en el panel. |
| Escribirle en vez de hablar | Cuadro de texto del panel: <http://127.0.0.1:8765> |

Jarvis **no habla si no le preguntas**: arranca en silencio y no saluda. Solo avisa solo cuando termina un temporizador o una tarea que tú le pediste.

**Privacidad.** El micrófono queda abierto para dos detectores locales: el modelo `hey_jarvis` y una búsqueda de "Jarvis" en frases cortas (de 4 s o menos). Las conversaciones largas no se transcriben. Nada sale del computador hasta que dices "Jarvis". Después, el texto de tu orden va a Gemini y la respuesta a la voz de Microsoft.

## Qué puede hacer

**Apps y ventanas**
- "Abre Codex / Spotify / la calculadora / Visual Studio Code": cualquier app del menú Inicio.
- "Cierra Spotify".
- "Cambia a Chrome".
- "¿Qué ventanas tengo abiertas?"
- "Cierra esta ventana" (pide confirmación).
- "Muestra el escritorio".
- "Maximiza", "nueva pestaña", "guarda", "deshacer": atajos de teclado.
- "Escribe: hola, ¿cómo estás?" escribe donde esté el cursor (dictado, con tildes y ñ).

**Sistema**
- "Sube / baja el volumen", "volumen al 30", "silencia".
- "Brillo al 50", "¿cuánto brillo tengo?"
- "Pausa la música", "siguiente canción", "anterior": Spotify, YouTube o cualquier reproductor.
- "¿Cuánta batería tengo?", "¿cuánto espacio tengo en disco?", "¿cuál es mi IP?"
- "Toma una captura de pantalla": se guarda en el Escritorio.
- "Apaga la pantalla".
- "Bloquea el computador".
- "Apaga / reinicia / suspende el PC": pide confirmación. Apagar y reiniciar esperan 30 s; di "cancela el apagado" para detenerlo.

**Información**
- "¿Qué clima hace?", "¿va a llover en Bogotá?": Open-Meteo, al instante. Usa tu ciudad si no dices otra.
- "Noticias de tecnología", "últimas noticias de Colombia": Google News en español.
- "¿Cuánto son 100 dólares en pesos?": cambio del día.
- "¿Quién fue Gabriel García Márquez?": Wikipedia o búsqueda web.
- "Busca en internet …": varios motores con respaldo.
- "Buenos días" o "resumen del día": hora, clima y 3 titulares.
- Traducciones, cálculos, conversiones de unidades y chistes los responde directamente.

**Pantalla y archivos**
- "¿Qué dice este error?", "¿qué hay en mi pantalla?": mira la pantalla con Gemini.
- "¿Qué archivos descargué ayer entre las 6 y las 8?", "busca el PDF de la factura".
- "Abre la carpeta Descargas", "lee este archivo", "¿qué hay en el portapapeles?"

**Música, mensajes y correo**
- "Pon Shakira en YouTube": reproduce el primer video directamente.
- "Mándale un WhatsApp al 3001234567 diciendo que llego tarde": deja el mensaje listo y **tú** pulsas enviar.
- "Escribe un correo a juan@correo.com sobre la reunión": abre el borrador en Gmail y **tú** lo envías.

**Productividad**
- "Pon un temporizador de 10 minutos", "recuérdame en 20 minutos llamar a mamá".
- "Recuerda que mi cita es el viernes" y "¿qué te pedí que recordara?": notas.

**Inteligencia extra y desarrollo**
- "Pregúntale a Codex qué es una API REST": consulta a Codex sin que pueda modificar archivos.
- "Haz una app de notas en Python con Codex": Codex programa en segundo plano dentro de `JARVIS/proyectos/`.
- "Abre el Bloc de notas y escribe una lista de compras": control del escritorio por clics con Windows-Use.

## Comparación con otros JARVIS de GitHub

| Función | Este JARVIS | [zaeemmughal/Jarvis](https://github.com/zaeemmughal/Jarvis) | [jlopezd/jarvis](https://github.com/jlopezd-DataScienceandAI/jarvis) (español) | [kunxxl/JARVIS](https://github.com/kunxxl/JARVIS) |
|---|---|---|---|---|
| Palabra de activación | Modelo hey_jarvis + nombre en frases cortas | "Jarvis" | hey_jarvis + nombre | "Hey Jarvis" |
| Voz a texto | Whisper medium local, con vocabulario | Groq Whisper (nube) | Whisper small local | Google |
| Detección de fin de frase | Silero VAD + ruido adaptativo | VAD adaptativo | WebRTC VAD + ruido | — |
| Voz | Neural es-CO (Edge), respaldo Windows | Neural | ElevenLabs (pago) | pyttsx3 |
| Cerebro | Gemini con herramientas | Groq | Claude (pago) | Reglas |
| Mute y atajos globales | Ctrl+Alt+J / Ctrl+Alt+K / voz | Ctrl+M | Tecla de atajo | — |
| Apps, ventanas, atajos, dictado | ✓ | ✓ | Parcial | Parcial |
| Volumen, brillo, multimedia | ✓ | ✓ | Volumen y multimedia | — |
| Apagar/reiniciar con confirmación | ✓ | ✓ | — | ✓ (desactivado) |
| Clima, noticias, divisas | ✓ | ✓ | Clima | ✓ |
| Leer la pantalla (visión) | ✓ | — | ✓ | — |
| YouTube directo | ✓ | ✓ | Spotify | ✓ |
| WhatsApp y correo | Borrador; tú envías | Envía tras confirmar | — | Envía |
| Búsqueda de archivos por fecha | ✓ | Por nombre | Por nombre | — |
| Delegar programación (Codex) | ✓ | — | — | — |
| Control de escritorio por clics | ✓ (Windows-Use) | — | — | — |

Fuera por ahora:
- Rutinas o "modos" guardados.
- Pomodoro.
- Sincronización con Google Calendar.
- Lectura de correos.
- Enviar mensajes sin tu clic, a propósito.

## Ajustes (archivo `jarvis/.env`)

| Variable | Para qué |
|---|---|
| `WAKE_THRESHOLD=0.3` | Sensibilidad del modelo hey_jarvis. Súbelo si se activa solo; bájalo si no te oye. |
| `SILENCE_SECONDS=1.0` | Silencio que indica que terminaste de hablar. Súbelo si te corta. |
| `MIN_SPEECH_RMS=0.015` | Volumen mínimo de voz. Bájalo si hablas muy bajo. |
| `WHISPER_MODEL=medium` | Precisión de la transcripción (`small` es más rápido, `large-v3-turbo` más preciso). |
| `EDGE_VOICE=es-CO-GonzaloNeural` | Voz. Ejemplos: `es-CO-SalomeNeural`, `es-MX-JorgeNeural`. `TTS_PROVIDER=sapi` usa la voz de Windows sin internet. |
| `USER_LOCATION` | Tu ciudad, para el clima y las noticias. |
| `OPENAI_MODEL` / `OPENAI_SMART_MODEL` | Modelos de Gemini (rápido / difícil). |

## Arrancar

```powershell
cd "U:\6TO SEMESTRE\Desarrollo de Aplicaciones empresariales\JARVIS\jarvis"
$env:PYTHONUTF8=1; ..\.venv\Scripts\daxton.exe ui
```

Si Gemini responde con error, normalmente está saturado (servicio gratuito). Espera unos segundos o cambia el modelo en `.env`.
