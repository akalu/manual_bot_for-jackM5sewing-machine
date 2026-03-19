# Bot Katty - Asistente Técnico de Manuales

Este es un bot de Telegram con Inteligencia Artificial utilizando Gemini 2.5 Flash, diseñado para responder dudas técnicas basándose en un manual en PDF y proporcionando las hojas del manual extraídas dinámicamente.

## 🚀 Despliegue en Coolify

Este proyecto ya está optimizado con su `Dockerfile` para ser desplegado en [Coolify](https://coolify.io/) u otro servidor de contenedores de manera instantánea.

### Pasos para Coolify:

1. **Sube el código a GitHub**: Haz commit de tu código y súbelo a un repositorio (privado recomendado). El `.gitignore` se asegurará de que tu `.env` NO se suba para proteger tus claves.
2. **Conecta tu Repositorio en Coolify**: Añade un nuevo proyecto en Coolify, selecciona "GitHub" u origen de Git y elige la rama principal (ej. `main`).
3. **Build Pack**: Coolify detectará automáticamente el archivo `Dockerfile` en el repositorio base. Selecciona el modo constructivo de Docker.
4. **Configurar Entorno (¡CRÍTICO!)**: Como el `.env` no se subirá a GitHub, tienes que agregar tus claves exclusivas en el dashboard de Coolify. Ve a la pestaña de **Environment Variables (Secretos)** de tu servicio en Coolify y añade las mismas 3 claves de tu computadora:
   - `TELEGRAM_BOT_TOKEN=xxxxxxxxxxxxxx`
   - `AUTHORIZED_USER_IDS=xxxxxxxxxxx,xxxxxxxxxxx`
   - `GEMINI_API_KEY=xxxxxxxxxxxxxx`
5. **Acepta y Despliega**: Haz clic en "Deploy". Coolify construirá el contenedor de Python y lo dejará corriendo 24/7. 

## 📝 Notas del Manual PDF
Asegúrate de que el documento `manual-JACK-M5.pdf` se encuentre en la raíz de este proyecto y SÍ hazle commit a GitHub para que Docker lo pueda empaquetar y ponerlo a disposición del Bot en el servidor.
