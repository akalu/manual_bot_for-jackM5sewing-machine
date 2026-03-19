import os
import logging
import re
import fitz  # PyMuPDF
from dotenv import load_dotenv
from telegram import Update, ReplyKeyboardMarkup, KeyboardButton
from telegram.ext import (
    ApplicationBuilder,
    CommandHandler,
    MessageHandler,
    filters,
    ContextTypes,
)
from google import genai
from google.genai import types

# Cargar variables del archivo .env
load_dotenv()

# ==========================================
# 1. CONFIGURACIÓN DE CLAVES Y VARIABLES
# ==========================================
TELEGRAM_BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")
# IDs autorizados separados por coma en el .env
_raw_ids = os.getenv("AUTHORIZED_USER_IDS", "")
AUTHORIZED_USER_IDS = [int(uid.strip()) for uid in _raw_ids.split(",") if uid.strip().isdigit()]
MANUAL_PDF_PATH = "manual-JACK-M5.pdf"

# --- CONFIGURACIÓN DE GEMINI ---
# Como generaste tu API Key directamente en Google Cloud Console (Generative Language API)
# la configuración es tan simple como usar AI Studio. No necesitas configuración compleja de Vertex.
USE_VERTEX_AI = False
# Estas variables no se usarán, déjalas así:
GOOGLE_CLOUD_PROJECT = ""
GOOGLE_CLOUD_LOCATION = ""

logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s", level=logging.INFO
)
logger = logging.getLogger(__name__)

# Inicializar cliente
if USE_VERTEX_AI:
    # IMPORTANTE: Asegúrate de haber hecho `gcloud auth application-default login` en tu PC
    gemini_client = genai.Client(
        vertexai=True, 
        project=GOOGLE_CLOUD_PROJECT, 
        location=GOOGLE_CLOUD_LOCATION
    )
else:
    # Para AI Studio
    API_KEY = os.getenv("GEMINI_API_KEY")
    gemini_client = genai.Client(api_key=API_KEY)

# Instrucciones del sistema
SYSTEM_INSTRUCTION = (
    "Eres un asistente experto técnico, diseñado exclusivamente para ayudar a mi hermana con su trabajo. "
    "Ella te hará preguntas sobre el funcionamiento de una máquina basándose en un manual. "
    "REGLAS CRÍTICAS: "
    "1. El manual de contexto está en inglés, pero tú DEBES responder SIEMPRE en Español. "
    "2. Basa tus respuestas ÚNICAMENTE en la información del manual. "
    "3. Al final de tu respuesta, SIEMPRE DEBES decir de qué páginas sacaste la respuesta. "
    "4. Tienes la capacidad de analizar imágenes. Si ella sube una foto de una pieza, debes explicarla basándote en el manual. "
    "5. REGLA DE IMÁGENES: Dado que tienes contexto visual del documento PDF, cuando des una explicación de una parte de la máquina o procedimiento, "
    "puedes enviarle la imagen exacta de la hoja del manual donde están los diagramas. Para hacer esto, simplemente escribe esta etiqueta exacta en tu respuesta: "
    "[IMAGE: numero_pagina] (ejemplo: [IMAGE: 12] si quieres mostrar la página 12 del PDF suministrado). "
    "Puedes usar esta etiqueta múltiples veces si quieres mostrar múltiples páginas."
)


class UserState:
    """Estado independiente por usuario: cada uno tiene su propio chat y memoria."""
    def __init__(self):
        self.chat_session = None
        self.is_conversation_active = False

# Estado global compartido (caché del documento) + estados por usuario
uploaded_document = None
user_states: dict[int, UserState] = {}

def get_user_state(user_id: int) -> UserState:
    """Obtiene o crea el estado para un usuario autorizado."""
    if user_id not in user_states:
        user_states[user_id] = UserState()
    return user_states[user_id]

def init_gemini_document():
    """Sube el documento a Gemini (Sin caché de cuota pagada)."""
    global uploaded_document
    if not os.path.exists(MANUAL_PDF_PATH):
        logger.warning(f"No se encontró el manual: {MANUAL_PDF_PATH}.")
        return

    logger.info("Subiendo el manual a Google AI Studio...")
    uploaded_file = gemini_client.files.upload(
        path=MANUAL_PDF_PATH,
        config={'display_name': 'Manual Maquina'}
    )
    uploaded_document = uploaded_file
    logger.info(f"✅ Manual subido exitosamente: {uploaded_file.uri}")

def start_new_gemini_chat(user_id: int):
    """Inicia una nueva sesión de chat para un usuario específico."""
    chat = gemini_client.chats.create(
        model="gemini-2.5-flash",
        config=types.GenerateContentConfig(
            system_instruction=SYSTEM_INSTRUCTION,
            temperature=0.1,  
        )
    )
    
    us = get_user_state(user_id)
    us.chat_session = chat
    return chat

# ==========================================
# 3. EXTRACCIÓN DE IMÁGENES DEL PDF NATIVO
# ==========================================
def extract_page_image(page_number: int, output_path: str):
    try:
        if not os.path.exists(MANUAL_PDF_PATH):
            return False
        doc = fitz.open(MANUAL_PDF_PATH)
        actual_page = max(0, min(page_number - 1, len(doc) - 1))
        page = doc.load_page(actual_page)
        
        mat = fitz.Matrix(2.0, 2.0)
        pix = page.get_pixmap(matrix=mat)
        pix.save(output_path)
        doc.close()
        return True
    except Exception as e:
        logger.error(f"Error extrayendo imagen del PDF: {e}")
        return False

# ==========================================
# 4. VERIFICACIÓN Y RUTINAS DE TELEGRAM
# ==========================================
def is_authorized(update: Update) -> bool:
    user_id = update.effective_user.id
    if user_id not in AUTHORIZED_USER_IDS:
        return False
    return True

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not is_authorized(update):
        return

    keyboard = [
        [KeyboardButton("Empezar conversacion")],
        [KeyboardButton("Terminar conversacion")],
        [KeyboardButton("Descargar manual completo")]
    ]
    reply_markup = ReplyKeyboardMarkup(keyboard, resize_keyboard=True)
    
    await update.message.reply_text(
        "¡Hola! Soy tu asistente técnico de manuales. \n\n"
        "🟢 Presiona *'Empezar conversacion'* para iniciar a preguntar.\n"
        "🔴 Presiona *'Terminar conversacion'* para borrar mi memoria de chat.\n"
        "📥 Presiona *'Descargar manual completo'* si deseas el PDF entero.",
        reply_markup=reply_markup,
        parse_mode="Markdown"
    )

async def handle_text(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not is_authorized(update):
        return

    text = update.message.text
    user_id = update.effective_user.id
    us = get_user_state(user_id)

    if text == "Empezar conversacion":
        us.is_conversation_active = True
        start_new_gemini_chat(user_id) 
        await update.message.reply_text("¡Conversación empezada! He reseteado el hilo. ¿Qué duda tienes sobre la máquina?")
        return
        
    elif text == "Terminar conversacion":
        us.is_conversation_active = False
        us.chat_session = None 
        await update.message.reply_text("Entendido. He borrado lo que hablamos recién.")
        return

    elif text == "Descargar manual completo":
        if os.path.exists(MANUAL_PDF_PATH):
            await update.message.reply_text("Enviando el manual completo, por favor espera... 📁")
            with open(MANUAL_PDF_PATH, 'rb') as doc:
                await update.message.reply_document(document=doc, filename="Manual_JACK_M5.pdf")
        return

    if not us.is_conversation_active:
        await update.message.reply_text("Por favor, presiona el botón 'Empezar conversacion' en tu teclado antes de consultarme.")
        return

    if us.chat_session is None:
        start_new_gemini_chat(user_id)

    await update.message.reply_text("Revisando el manual en la memoria... ⏳")

    try:
        # Preparamos los contenidos a enviar. 
        contents = []
        
        # Si es el primer mensaje del chat, inyectamos el documento PDF entero
        try:
            history = us.chat_session.get_history()
            is_first_message = len(history) == 0
        except Exception:
            is_first_message = True
        
        if is_first_message and uploaded_document:
            contents.append(
                types.Part.from_uri(
                    file_uri=uploaded_document.uri, 
                    mime_type=uploaded_document.mime_type
                )
            )
            
        contents.append(text)
        try:
            response = us.chat_session.send_message(contents)
            response_text = response.text
        except Exception as e:
            # Detectar si el archivo de Google expiró (duran 48 horas en los servidores)
            if "404" in str(e) or "NOT_FOUND" in str(e) or "not found" in str(e).lower():
                logger.warning("El manual expiró en los servidores de Google (48h). Resubiéndolo automáticamente...")
                init_gemini_document() # Resubimos el PDF local
                
                # Recreamos el contenido con el nuevo enlace generado
                contents[0] = types.Part.from_uri(
                    file_uri=uploaded_document.uri, 
                    mime_type=uploaded_document.mime_type
                )
                # Reintentamos enviar
                response = us.chat_session.send_message(contents)
                response_text = response.text
            else:
                raise e

        image_tags = re.findall(r'\[IMAGE:\s*(\d+)\]', response_text)
        clean_text = re.sub(r'\[IMAGE:\s*\d+\]', '', response_text).strip()
        
        if image_tags:
            temp_files = []
            for page_str in image_tags:
                page_num = int(page_str)
                temp_path = f"temp_page_{user_id}_{page_num}.png"
                if extract_page_image(page_num, temp_path):
                    temp_files.append(temp_path)
            
            if temp_files:
                for tf in temp_files:
                    with open(tf, 'rb') as photo:
                        await update.message.reply_photo(photo)
                    os.remove(tf)
                await update.message.reply_text(clean_text)
            else:
                await update.message.reply_text(clean_text)
        else:
            await update.message.reply_text(clean_text)
        
    except Exception as e:
        logger.error(f"Error de GenAI: {e}")
        await update.message.reply_text("Lo siento, tuve un problema comunicándome con los servidores de Google Cloud.")

async def handle_photo(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not is_authorized(update):
        return

    user_id = update.effective_user.id
    us = get_user_state(user_id)
        
    if not us.is_conversation_active:
        await update.message.reply_text("Presiona 'Empezar conversacion' primero.")
        return
        
    await update.message.reply_text("Analizando tu imagen... ⏳")
    
    try:
        photo_file = await update.message.photo[-1].get_file()
        file_path = f"temp_user_photo_{user_id}.jpg"
        await photo_file.download_to_drive(file_path)
        
        caption = update.message.caption or "¿Qué dice el manual acerca de la parte que se muestra en esta foto?"
        
        contents = []
        document_part_index = -1
        try:
            is_first_message = len(us.chat_session.get_history() or []) == 0
        except:
            is_first_message = True
            
        if is_first_message and uploaded_document:
            contents.append(
                types.Part.from_uri(
                    file_uri=uploaded_document.uri, 
                    mime_type=uploaded_document.mime_type
                )
            )
            document_part_index = 0
            
        contents.append(
            types.Part.from_uri(
                file_uri=gemini_image.uri, 
                mime_type=gemini_image.mime_type
            )
        )
        contents.append(caption)
        try:
            response = us.chat_session.send_message(contents)
            response_text = response.text
        except Exception as e:
            if "404" in str(e) or "NOT_FOUND" in str(e) or "not found" in str(e).lower():
                logger.warning("El manual expiró en los servidores de Google (48h). Resubiéndolo automáticamente...")
                init_gemini_document()
                if document_part_index != -1: # Only update if document was originally part of contents
                    contents[document_part_index] = types.Part.from_uri(
                        file_uri=uploaded_document.uri, 
                        mime_type=uploaded_document.mime_type
                    )
                response = us.chat_session.send_message(contents)
                response_text = response.text
            else:
                raise e
        
        image_tags = re.findall(r'\[IMAGE:\s*(\d+)\]', response_text)
        clean_text = re.sub(r'\[IMAGE:\s*\d+\]', '', response_text).strip()
        
        if image_tags:
            for page_str in image_tags:
                page_num = int(page_str)
                temp_path = f"temp_page_{user_id}_{page_num}.png"
                if extract_page_image(page_num, temp_path):
                    with open(temp_path, 'rb') as photo:
                        await update.message.reply_photo(photo)
                    os.remove(temp_path)
        
        await update.message.reply_text(clean_text)
        
        if os.path.exists(file_path):
            os.remove(file_path)
            
    except Exception as e:
         await update.message.reply_text("Hubo un error analizando la foto.")

def main() -> None:
    # 1. Cargar PDF en la nube
    init_gemini_document()

    # 2. Iniciar el Bot
    application = ApplicationBuilder().token(TELEGRAM_BOT_TOKEN).build()
    application.add_handler(CommandHandler("start", start))
    application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_text))
    application.add_handler(MessageHandler(filters.PHOTO, handle_photo))

    print("✅ Bot encendido y usando AI Studio...")
    application.run_polling(allowed_updates=Update.ALL_TYPES)

if __name__ == "__main__":
    main()
