# JARVIS: asistente de voz en español para Windows

Asistente al estilo JARVIS que se activa con tu voz, entiende español y controla tu computador.

## Qué puede hacer

- **Activación por voz**: di "Jarvis" o "Hey Jarvis". También puedes mantener presionada la barra espaciadora en el panel.
- **Silencio**: no habla si no le preguntas. Se silencia con Ctrl+Alt+J o diciendo "deja de escuchar".
- **Apps y ventanas**: abre y cierra cualquier programa, cambia de ventana, usa atajos de teclado y dicta texto donde esté el cursor.
- **Sistema**: volumen, brillo, música (pausa y siguiente), batería, disco, IP, capturas, bloqueo, y apagar o reiniciar con confirmación.
- **Información**: clima al instante, noticias en español, cambio de divisas, Wikipedia, búsqueda web y "resumen del día".
- **Documentos**: busca archivos por nombre o por fecha ("lo que descargué ayer") y resume PDF, Word, Excel y PowerPoint.
- **Pantalla**: "¿qué dice este error?" mira la pantalla y lo explica.
- **YouTube, WhatsApp y correo**: reproduce videos directamente y deja mensajes y correos listos para que tú los envíes.
- **Productividad**: temporizadores, recordatorios y notas.
- **Programación**: consulta a Codex o le encarga desarrollar software en segundo plano.
- **Control del escritorio**: tareas de varios pasos por clics con Windows-Use.

La guía completa de comandos, atajos y ajustes está en [FUNCIONES.md](FUNCIONES.md).

## Tecnología

Whisper local (reconocimiento de voz) · Silero VAD · openWakeWord · Gemini con herramientas · voz neural Edge (es-CO) · Python.

Basado en [Daxton AI](https://github.com/Tech-Cowboy/jarvis) y [Windows-Use](https://github.com/Jeomon/Windows-Use) (licencia MIT).

## Arrancar

1. Crea el entorno: `python -m venv .venv` y luego `.venv\Scripts\pip install -e "./jarvis[audio,ollama,openai,whisper,ui]" -e ./windows-use openwakeword edge-tts miniaudio pypdf python-docx openpyxl python-pptx`.
2. Copia `jarvis/.env.example` a `jarvis/.env` y pon tu clave de Gemini en `OPENAI_API_KEY` y en `GOOGLE_API_KEY`.
3. Haz doble clic en `JARVIS.bat`.
