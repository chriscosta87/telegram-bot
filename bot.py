import logging
from telegram import (
    Update,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
)
from telegram.ext import (
    Application,
    CommandHandler,
    ContextTypes,
    MessageHandler,
    CallbackQueryHandler,
    filters,
)

# --- Logging ---
logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO,
)
logger = logging.getLogger(__name__)

# --- KONFIGURATION ---

# 🔑 Dein Bot-Token von @BotFather:
BOT_TOKEN = "8220908473:AAEhlFNu9k_ELeHulEa1v_rSGLuqR67PU84"

# Deine Supergroup mit Topics (Main Chat + Topics)
MAIN_CHAT_ID = -1003471273602      # Hauptchat (ohne Topic)
FORUM_CHAT_ID = MAIN_CHAT_ID       # Alias, ist derselbe Chat

# Topic IDs (message_thread_id)
IDEEN_TOPIC_ID = 294               # Ideen für Bot Weiterentwicklung
SCHULUNG_TOPIC_ID = 420            # Schulungsvideos
TECHMEETING_TOPIC_ID = 423         # Fragen fürs Tech-Meeting
SUPPORT_TOPIC_ID = 293             # Chat Support "Trader für Trader"

# Admin (Privatchat) – DIESE ID MUSS DEINE User-ID SEIN (von /myid)
ADMIN_CHAT_ID = 1982338789


# --- Helper ---

def is_from_bot(update: Update) -> bool:
    """
    Verhindert nur Loops mit eigenen Nachrichten.
    Bei Callbacks blocken wir NICHT.
    """
    msg = update.effective_message
    if msg and msg.from_user and msg.from_user.is_bot:
        return True
    return False


# --- Commands ---

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "Hallo! Ich helfe dabei, Nachrichten in die richtigen Topics zu sortieren "
        "und Anfragen an den Admin weiterzuleiten. 😊"
    )


async def myid(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """
    Gibt dir deine User-ID und die aktuelle Chat-ID aus.
    Im Privat-Chat mit dem Bot: User-ID == Chat-ID.
    """
    user = update.effective_user
    chat = update.effective_chat

    text = (
        f"Deine User-ID: {user.id}\n"
        f"Chat-ID: {chat.id}"
    )
    await update.message.reply_text(text)


async def test_admin(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """
    Schickt eine Testnachricht an den Admin-Chat (ADMIN_CHAT_ID).
    So sehen wir, ob der Bot dem Admin überhaupt schreiben darf.
    """
    try:
        await context.bot.send_message(
            chat_id=ADMIN_CHAT_ID,
            text=f"Testnachricht vom Bot. Ausgelöst von User {update.effective_user.id}."
        )
        await update.message.reply_text("✅ Testnachricht an den Admin wurde verschickt (sofern alles korrekt ist).")
    except Exception:
        logger.exception("Fehler in test_admin:")
        await update.message.reply_text("❌ Konnte keine Nachricht an den Admin schicken. Sieh ins Terminal-Log.")


# --- Message-Handler ---

async def handle_messages(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """
    Verarbeitet normale Nachrichten:
      - Hauptchat (kein Topic) → in Support-Topic weiterleiten, Original löschen
      - Topics:
          - Ideen-Topic: Auto-Antwort, an Admin, löschen
          - Schulungsvideos-Topic: Buttons anzeigen, Löschen nach Button
          - Techmeeting-Topic: Buttons anzeigen, Löschen nach Button
    """
    if is_from_bot(update):
        return

    msg = update.effective_message
    if msg is None:
        return

    # 🔒 Admin-Nachrichten ignorieren (damit du nicht wie ein normaler User behandelt wirst)
    if msg.from_user and msg.from_user.id == ADMIN_CHAT_ID:
        logger.info("Nachricht vom Admin ignoriert.")
        return

    chat_id = msg.chat_id
    thread_id = msg.message_thread_id  # None, wenn kein Topic

    logger.info(f"handle_messages: chat_id={chat_id}, thread_id={thread_id}")

    # --- Fall: Nachricht im Hauptchat (ohne Topic) ---
    # → direkt in Support-Topic weiterleiten, dann Original löschen
    if chat_id == MAIN_CHAT_ID and thread_id is None:
        logger.info("Nachricht im Hauptchat ohne Topic -> Support-Topic")
        try:
            await context.bot.forward_message(
                chat_id=FORUM_CHAT_ID,
                from_chat_id=chat_id,
                message_id=msg.message_id,
                message_thread_id=SUPPORT_TOPIC_ID,
            )
            await context.bot.delete_message(
                chat_id=chat_id,
                message_id=msg.message_id,
            )
        except Exception:
            logger.exception("Fehler beim Weiterleiten aus Hauptchat")
        return

    # Ab hier: nur im Forum-Chat reagieren
    if chat_id != FORUM_CHAT_ID:
        logger.info("Nicht der Forum-Chat, ignoriert.")
        return

    # --- Topic "Ideen für Bot Weiterentwicklung" ---
    if thread_id == IDEEN_TOPIC_ID:
        logger.info("Nachricht im IDEEN-Topic erkannt.")
        try:
            reply_text = (
                "Danke für Deine Anfrage. Diese wurde an den Admin weitergeleitet. "
                "Sofern der Input valide ist, wird dieser vom Admin in die Gruppe gestellt."
            )
            await msg.reply_text(reply_text)

            # Nachricht an Admin weiterleiten
            await context.bot.forward_message(
                chat_id=ADMIN_CHAT_ID,
                from_chat_id=chat_id,
                message_id=msg.message_id,
            )

            # Original-Nachricht löschen
            await context.bot.delete_message(
                chat_id=chat_id,
                message_id=msg.message_id,
            )
        except Exception:
            logger.exception("Fehler im Ideen-Topic")
        return

    # --- Topic "Schulungsvideos" ---
    if thread_id == SCHULUNG_TOPIC_ID:
        logger.info("Nachricht im SCHULUNG-Topic erkannt.")
        try:
            mid = msg.message_id
            keyboard = [
                [
                    InlineKeyboardButton("Ja", callback_data=f"sv_yes:{mid}"),
                    InlineKeyboardButton("Nein", callback_data=f"sv_no:{mid}"),
                ]
            ]
            reply_markup = InlineKeyboardMarkup(keyboard)

            await msg.reply_text(
                "Willst Du zu einem bestimmten Thema ein Schulungsvideo?",
                reply_markup=reply_markup,
            )
            # Original wird erst nach Button-Klick gelöscht
        except Exception:
            logger.exception("Fehler im Schulungsvideo-Topic")
        return

    # --- Topic "Fragen für das nächste Techmeeting" ---
    if thread_id == TECHMEETING_TOPIC_ID:
        logger.info("Nachricht im TECHMEETING-Topic erkannt.")
        try:
            mid = msg.message_id
            keyboard = [
                [
                    InlineKeyboardButton("Ja", callback_data=f"tm_yes:{mid}"),
                    InlineKeyboardButton("Nein", callback_data=f"tm_no:{mid}"),
                ]
            ]
            reply_markup = InlineKeyboardMarkup(keyboard)

            await msg.reply_text(
                "Willst du diese Frage am nächsten Tech Meeting beantwortet haben?",
                reply_markup=reply_markup,
            )
            # Original wird erst nach Button-Klick gelöscht
        except Exception:
            logger.exception("Fehler im Techmeeting-Topic")
        return

    # Support-Topic und andere Topics -> ignorieren, damit keine Loops entstehen
    logger.info("Nachricht in anderem Topic, ignoriert.")
    return


# --- Callback-Handler für Buttons ---

async def handle_callbacks(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """
    Verarbeitet Button-Klicks:
      - sv_yes / sv_no  für Schulungsvideos
      - tm_yes / tm_no  für Techmeeting-Fragen
    """
    query = update.callback_query
    if query is None:
        return

    await query.answer()  # kleines "Loading" beenden

    logger.info(f"Callback erhalten: data={query.data}, user_id={query.from_user.id}")

    data = query.data or ""
    chat = query.message.chat
    chat_id = chat.id

    logger.info(f"Callback chat_id={chat_id}")

    # Nur im Forum-Chat relevant
    if chat_id != FORUM_CHAT_ID:
        logger.info("Callback nicht im Forum-Chat, ignoriert.")
        return

    try:
        action, msg_id_str = data.split(":", 1)
        original_msg_id = int(msg_id_str)
    except ValueError:
        logger.warning(f"Unerwartetes callback_data: {data}")
        return

    logger.info(f"Callback action={action}, original_msg_id={original_msg_id}")

    # --- Schulungsvideos: Nein ---
    if action == "sv_no":
        try:
            # Nachricht in Support-Topic WEITERLEITEN (mit Absender-Anzeige)
            await context.bot.forward_message(
                chat_id=FORUM_CHAT_ID,
                from_chat_id=FORUM_CHAT_ID,
                message_id=original_msg_id,
                message_thread_id=SUPPORT_TOPIC_ID,
            )

            # Info im Topic
            await query.message.reply_text(
                "Deine Nachricht wurde in den Chat Support von Trader für Trader gesendet."
            )

            # Original-User-Nachricht löschen
            await context.bot.delete_message(
                chat_id=FORUM_CHAT_ID,
                message_id=original_msg_id,
            )

            # Bot-Frage mit Buttons löschen
            await context.bot.delete_message(
                chat_id=chat_id,
                message_id=query.message.message_id,
            )
        except Exception:
            logger.exception("Fehler bei sv_no")
        return

    # --- Schulungsvideos: Ja ---
    if action == "sv_yes":
        try:
            # Nachricht an Admin weiterleiten
            await context.bot.forward_message(
                chat_id=ADMIN_CHAT_ID,
                from_chat_id=FORUM_CHAT_ID,
                message_id=original_msg_id,
            )

            # Info im Topic
            await query.message.reply_text(
                "Deine Anfrage wurde weitergeleitet und schnellstmöglich bearbeitet."
            )

            # Original-User-Nachricht löschen
            await context.bot.delete_message(
                chat_id=FORUM_CHAT_ID,
                message_id=original_msg_id,
            )

            # Bot-Frage mit Buttons löschen
            await context.bot.delete_message(
                chat_id=chat_id,
                message_id=query.message.message_id,
            )
        except Exception:
            logger.exception("Fehler bei sv_yes")
        return

    # --- Techmeeting: Nein ---
    if action == "tm_no":
        try:
            # Nachricht in Support-Topic WEITERLEITEN (mit Absender-Anzeige)
            await context.bot.forward_message(
                chat_id=FORUM_CHAT_ID,
                from_chat_id=FORUM_CHAT_ID,
                message_id=original_msg_id,
                message_thread_id=SUPPORT_TOPIC_ID,
            )

            await query.message.reply_text(
                "Deine Nachricht wurde in den Chat Support von Trader für Trader gesendet."
            )

            await context.bot.delete_message(
                chat_id=FORUM_CHAT_ID,
                message_id=original_msg_id,
            )

            # Bot-Frage mit Buttons löschen
            await context.bot.delete_message(
                chat_id=chat_id,
                message_id=query.message.message_id,
            )
        except Exception:
            logger.exception("Fehler bei tm_no")
        return

    # --- Techmeeting: Ja ---
    if action == "tm_yes":
        try:
            # Frage an Admin weiterleiten
            await context.bot.forward_message(
                chat_id=ADMIN_CHAT_ID,
                from_chat_id=FORUM_CHAT_ID,
                message_id=original_msg_id,
            )

            await query.message.reply_text(
                "Danke für deine Frage. Diese wird im Rahmen des nächsten Tech Meetings beantwortet."
            )

            await context.bot.delete_message(
                chat_id=FORUM_CHAT_ID,
                message_id=original_msg_id,
            )

            # Bot-Frage mit Buttons löschen
            await context.bot.delete_message(
                chat_id=chat_id,
                message_id=query.message.message_id,
            )
        except Exception:
            logger.exception("Fehler bei tm_yes")
        return


# --- main() ---

def main():
    app = Application.builder().token("8220908473:AAEhlFNu9k_ELeHulEa1v_rSGLuqR67PU84").build()

    # Commands
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("myid", myid))
    app.add_handler(CommandHandler("test_admin", test_admin))

    # Nachrichten-Handler (für Hauptchat + Topics)
    app.add_handler(
        MessageHandler(
            filters.ALL & ~filters.StatusUpdate.ALL,
            handle_messages,
        )
    )

    # Callback-Handler (Buttons)
    app.add_handler(CallbackQueryHandler(handle_callbacks))

    logger.info("Bot startet...")
    app.run_polling()


if __name__ == "__main__":
    main()


