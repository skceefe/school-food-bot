# reminder.py
"""
Фоновый скрипт для отправки разовых напоминаний о низком балансе.
Запускается по расписанию (например, раз в день в 20:00).
Столбцы: AQ - флаг напоминания, AR - статус отправки.
"""
import logging
import asyncio
from telegram import Bot
from telegram.error import TelegramError
from config import TELEGRAM_BOT_TOKEN, SHEET_NAME
from sheets import get_sheet, get_child_balance

# Настройка логирования
logging.basicConfig(
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    level=logging.INFO
)
logger = logging.getLogger(__name__)

async def send_reminder(bot: Bot, chat_id: int, child_name: str, balance: int):
    """
    Отправляет одно напоминание родителю.
    """
    days_left = balance // 500
    message = (
        f"🔔 *Напоминание о балансе*\n\n"
        f"Уважаемый родитель!\n"
        f"Баланс питания ребёнка *{child_name}* составляет *{balance} руб.*\n"
        f"Этого хватит примерно на *{days_left}* дней.\n\n"
        f"Пожалуйста, пополните баланс в ближайшее время.\n"
        f"Реквизиты можно получить в боте по кнопке «🔄 Пополнить баланс»."
    )
    try:
        await bot.send_message(
            chat_id=chat_id,
            text=message,
            parse_mode='Markdown'
        )
        logger.info(f"Напоминание отправлено для {child_name} (chat_id: {chat_id})")
        return True
    except TelegramError as e:
        logger.error(f"Ошибка отправки сообщения для {child_name} (chat_id: {chat_id}): {e}")
        return False

def get_rows_for_reminder(worksheet):
    """
    Возвращает список кортежей (row, chat_id) для строк,
    где флаг напоминания (AQ) активен, а статус отправки (AR) пуст.
    """
    try:
        # Получаем все значения из столбцов AQ (43) и AR (44), A (1)
        col_aq = worksheet.col_values(43)  # AQ - флаг напоминания
        col_ar = worksheet.col_values(44)  # AR - статус отправки
        col_a = worksheet.col_values(1)    # A - chat_id

        rows_to_notify = []
        for i in range(1, len(col_aq) + 1):
            # Проверяем условия: AQ содержит текст, AR пуст, A не пуст
            flag_value = col_aq[i-1] if i <= len(col_aq) else ""
            sent_value = col_ar[i-1] if i <= len(col_ar) else ""
            chat_id_value = col_a[i-1] if i <= len(col_a) else ""
            
            if (flag_value and "отправить напоминание" in flag_value.lower() and
                not sent_value and
                chat_id_value):
                rows_to_notify.append((i, chat_id_value))
        
        logger.info(f"Найдено {len(rows_to_notify)} строк для напоминания.")
        return rows_to_notify
    except Exception as e:
        logger.error(f"Ошибка при поиске строк для напоминания: {e}")
        return []

def mark_reminder_sent(worksheet, row):
    """
    Ставит отметку 'да' в столбце AR после отправки напоминания.
    """
    try:
        worksheet.update_cell(row, 44, "да")  # AR = 44
        logger.info(f"Строка {row}: Отметка 'да' поставлена в AR.")
        return True
    except Exception as e:
        logger.error(f"Ошибка при установке отметки в строке {row}: {e}")
        return False

def clear_reminder_sent(worksheet, row):
    """
    Очищает столбец AR (ставит пустую строку), если флаг напоминания снят.
    """
    try:
        worksheet.update_cell(row, 44, "")  # AR = 44
        logger.info(f"Строка {row}: Отметка 'да' очищена из AR.")
        return True
    except Exception as e:
        logger.error(f"Ошибка при очистке отметки в строке {row}: {e}")
        return False

async def check_and_send_reminders():
    """
    Основная функция: проверяет таблицу и отправляет напоминания.
    """
    logger.info("=== ЗАПУСК ПРОВЕРКИ НАПОМИНАНИЙ ===")

    # 1. Инициализируем бота
    bot = Bot(token=TELEGRAM_BOT_TOKEN)

    # 2. Получаем лист таблицы
    worksheet = get_sheet()
    if not worksheet:
        logger.error("Не удалось загрузить лист таблицы. Проверка прервана.")
        return

    logger.info(f"Лист '{SHEET_NAME}' загружен. Начинаю проверку...")

    # 3. Получаем строки, требующие напоминания (AQ = "отправить напоминание", AR = пусто)
    rows_to_notify = get_rows_for_reminder(worksheet)
    logger.info(f"Найдено {len(rows_to_notify)} строк для обработки.")

    sent_count = 0
    cleared_count = 0

    # 4. Обрабатываем каждую строку
    for row, chat_id_str in rows_to_notify:
        try:
            chat_id = int(chat_id_str)
            child_name = worksheet.cell(row, 2).value  # Столбец B (ФИО)
            balance = get_child_balance(worksheet, row)  # Текущий баланс

            if not child_name:
                logger.warning(f"Строка {row}: Пропуск — пустое ФИО.")
                continue

            # Отправляем напоминание
            success = await send_reminder(bot, chat_id, child_name, balance)
            if success:
                # Ставим отметку "да" в столбце AR
                if mark_reminder_sent(worksheet, row):
                    logger.info(f"Строка {row}: Напоминание отправлено, отметка 'да' поставлена.")
                    sent_count += 1
                else:
                    logger.error(f"Строка {row}: Не удалось поставить отметку в таблице.")
            else:
                logger.warning(f"Строка {row}: Не удалось отправить напоминание. Отметка не ставится.")

        except (ValueError, TypeError) as e:
            logger.error(f"Строка {row}: Ошибка данных (chat_id '{chat_id_str}' не число?): {e}")
            continue
        except Exception as e:
            logger.error(f"Строка {row}: Непредвиденная ошибка: {e}")
            continue

    # 5. ДОПОЛНИТЕЛЬНО: Очищаем отметки "да", если баланс пополнен (флаг AQ снят)
    try:
        col_aq = worksheet.col_values(43)  # AQ - флаг напоминания
        col_ar = worksheet.col_values(44)  # AR - статус отправки

        for i in range(1, len(col_aq) + 1):
            sent_value = col_ar[i-1] if i <= len(col_ar) else ""
            flag_value = col_aq[i-1] if i <= len(col_aq) else ""
            
            # Если отметка "да" стоит, а флага нет — очищаем
            if sent_value == "да":
                if not flag_value or "отправить напоминание" not in str(flag_value).lower():
                    if clear_reminder_sent(worksheet, i):
                        cleared_count += 1
                        logger.info(f"Строка {i}: Отметка 'да' очищена (баланс пополнен).")
    except Exception as e:
        logger.error(f"Ошибка при очистке старых отметок: {e}")

    logger.info(f"=== ПРОВЕРКА ЗАВЕРШЕНА ===\n"
                f"Отправлено напоминаний: {sent_count}\n"
                f"Очищено старых отметок: {cleared_count}")

def main():
    """
    Синхронная точка входа для запуска из cron/планировщика.
    """
    asyncio.run(check_and_send_reminders())

if __name__ == "__main__":
    main()