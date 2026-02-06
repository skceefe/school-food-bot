# bot_core.py
"""
Ядро Telegram-бота для учёта питания (v0.2).
Поддержка одного родителя для нескольких детей.
"""
import logging
from telegram import Update, ReplyKeyboardMarkup, KeyboardButton
from telegram.ext import (
    Application, CommandHandler, MessageHandler, filters, ContextTypes, ConversationHandler
)
from config import TELEGRAM_BOT_TOKEN
from sheets import get_sheet, find_child_row, get_child_balance, save_chat_id

logging.basicConfig(format='%(asctime)s - %(name)s - %(levelname)s - %(message)s', level=logging.INFO)
logger = logging.getLogger(__name__)

WAITING_FOR_NAME = 1

def get_main_keyboard():
    keyboard = [
        [KeyboardButton("💰 Баланс (все дети)")],
        [KeyboardButton("👥 Добавить ребёнка")],
        [KeyboardButton("🔄 Пополнить баланс")]
    ]
    return ReplyKeyboardMarkup(keyboard, resize_keyboard=True)

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    await update.message.reply_text(
        f"Привет, {user.first_name}!\n\n"
        "Я бот для учёта питания в школе.\n"
        "Для начала работы укажите ФИО вашего ребёнка (как в школьном списке):"
    )
    return WAITING_FOR_NAME

async def add_child(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "Укажите ФИО ребёнка, которого хотите добавить (как в школьном списке):"
    )
    return WAITING_FOR_NAME

async def process_child_name(update: Update, context: ContextTypes.DEFAULT_TYPE):
    child_name = update.message.text.strip()
    user_id = update.effective_user.id

    worksheet = get_sheet()
    if not worksheet:
        await update.message.reply_text("⚠️ Ошибка доступа к данным. Попробуйте позже.")
        return ConversationHandler.END

    # Ищем ребёнка по ФИО (независимо от chat_id)
    row = find_child_row(worksheet, child_name)
    if not row:
        await update.message.reply_text(
            f"❌ ФИО '{child_name}' не найдено.\n"
            "Проверьте правильность написания и попробуйте ещё раз:"
        )
        return WAITING_FOR_NAME

    # Сохраняем chat_id для этого ребёнка
    if save_chat_id(worksheet, row, user_id):
        # Проверяем, не привязан ли уже этот ребёнок к этому пользователю
        existing_chat_id = worksheet.cell(row, 1).value
        if str(existing_chat_id) == str(user_id):
            await update.message.reply_text(
                f"ℹ️ Ребёнок '{child_name}' уже был привязан к вашему аккаунту.\n"
                "Возвращаюсь в главное меню:",
                reply_markup=get_main_keyboard()
            )
        else:
            await update.message.reply_text(
                f"✅ Отлично! Вы привязаны к ребёнку: {child_name}\n"
                "Теперь вы можете использовать меню ниже:",
                reply_markup=get_main_keyboard()
            )
            logger.info(f"Пользователь {user_id} привязан к ребёнку '{child_name}' (строка {row})")
        return ConversationHandler.END
    else:
        await update.message.reply_text("⚠️ Ошибка при сохранении данных. Попробуйте позже.")
        return ConversationHandler.END

# В файле bot_core.py ЗАМЕНИТЕ функцию show_balance полностью:

async def show_balance(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    worksheet = get_sheet()
    if not worksheet:
        await update.message.reply_text("⚠️ Ошибка доступа к данным.")
        return

    try:
        # Ищем ВСЕ строки, где в столбце A указан chat_id пользователя
        col_a = worksheet.col_values(1)
        children_rows = []
        for i, chat_id in enumerate(col_a, start=1):
            if chat_id and str(chat_id) == str(user_id):
                children_rows.append(i)
    except Exception as e:
        logger.error(f"Ошибка поиска chat_id {user_id}: {e}")
        children_rows = []

    if not children_rows:
        await update.message.reply_text(
            "🔍 Не найдены привязанные дети.\n"
            "Используйте «👥 Добавить ребёнка» для привязки."
        )
        return

    # Формируем сводку по всем детям
    if len(children_rows) == 1:
        message = "💰 *Текущий баланс:*\n\n"
    else:
        message = "💰 *Баланс ваших детей:*\n\n"

    for row in children_rows:
        child_name = worksheet.cell(row, 2).value
        balance = get_child_balance(worksheet, row)
        days_left = balance // 500 if balance >= 0 else 0
        
        message += f"👤 *{child_name}*\n"
        message += f"   Баланс: {balance} руб.\n"
        message += f"   Дней питания: {days_left}\n\n"
    
    await update.message.reply_text(message, parse_mode='Markdown')

async def show_payment_info(update: Update, context: ContextTypes.DEFAULT_TYPE):
    message = (
        "🔄 Пополнение баланса\n\n"
        "Получатель: ООО 'ТОП-АГЕНТСТВО'\n"
        "ИНН: 6800010538\n"
        "Расчётный счёт: 40702810010001629612\n"
        "Банк: АО 'ТБанк'\n"
        "БИК: 044525974\n\n"
        "Назначение платежа: Питание [ФИО ребёнка]\n\n"
        "После оплаты сообщите администратору (@artem_ahch)."
    )
    await update.message.reply_text(message)

async def cancel(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("Действие отменено.")
    return ConversationHandler.END

def main():
    application = Application.builder().token(TELEGRAM_BOT_TOKEN).build()

    conv_handler = ConversationHandler(
        entry_points=[
            CommandHandler('start', start),
            MessageHandler(filters.Regex("^👥 Добавить ребёнка$"), add_child)
        ],
        states={
            WAITING_FOR_NAME: [
                MessageHandler(filters.TEXT & ~filters.COMMAND, process_child_name)
            ]
        },
        fallbacks=[CommandHandler('cancel', cancel)]
    )

    application.add_handler(conv_handler)
    application.add_handler(MessageHandler(filters.Regex("^💰 Баланс \\(все дети\\)$"), show_balance))
    application.add_handler(MessageHandler(filters.Regex("^🔄 Пополнить баланс$"), show_payment_info))

    logger.info("Бот v0.2 запущен...")
    application.run_polling()

if __name__ == '__main__':
    main()