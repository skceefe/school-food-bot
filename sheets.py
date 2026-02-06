# sheets.py
"""
Модуль для работы с Google Таблицей.
Обеспечивает чтение/запись данных, поиск записей.
Версия v0.2 (поддержка одного родителя для нескольких детей)
"""
import gspread
from google.oauth2.service_account import Credentials
from config import CREDENTIALS_PATH, SPREADSHEET_ID, SHEET_NAME

# Авторизация в Google Sheets API
def authorize_gsheets():
    """
    Авторизуется в Google Sheets API.
    """
    try:
        from config import CREDENTIALS_PATH, CREDENTIALS_JSON
        import gspread
        from google.oauth2.service_account import Credentials
        
        if not CREDENTIALS_JSON:
            print("[sheets] Ошибка: credentials не загружены.")
            return None
            
        scopes = ["https://www.googleapis.com/auth/spreadsheets"]
        
        # Создаем credentials прямо из словаря
        credentials = Credentials.from_service_account_info(
            CREDENTIALS_JSON,
            scopes=scopes
        )
        client = gspread.authorize(credentials)
        print(f"[sheets] Успешная авторизация для таблицы.")
        return client
    except Exception as e:
        print(f"[sheets] Ошибка авторизации: {e}")
        return None

# Получение листа (worksheet)
def get_sheet(client=None):
    """
    Возвращает лист (worksheet) по имени SHEET_NAME.
    Если client не передан, создаёт нового.
    """
    if client is None:
        client = authorize_gsheets()
    if client is None:
        return None
    try:
        spreadsheet = client.open_by_key(SPREADSHEET_ID)
        worksheet = spreadsheet.worksheet(SHEET_NAME)
        print(f"[sheets] Лист '{SHEET_NAME}' успешно загружен.")
        return worksheet
    except Exception as e:
        print(f"[sheets] Ошибка загрузки листа '{SHEET_NAME}': {e}")
        return None

# Поиск строки по ФИО ребёнка (v0.2 - возвращает первое совпадение)
def find_child_row(worksheet, child_name):
    """
    Ищет строку по ФИО ребёнка в столбце B.
    Возвращает номер строки (int) или None, если не найден.
    ВНИМАНИЕ: Возвращает ПЕРВОЕ совпадение по ФИО.
    """
    try:
        # Получаем все значения из столбца B (ФИО)
        names = worksheet.col_values(2)  # B - это столбец 2
        for i, name in enumerate(names, start=1):
            if name and name.strip().lower() == child_name.strip().lower():
                print(f"[sheets] Найдено ФИО '{child_name}' в строке {i}.")
                return i
        print(f"[sheets] ФИО '{child_name}' не найдено.")
        return None
    except Exception as e:
        print(f"[sheets] Ошибка поиска ФИО '{child_name}': {e}")
        return None

# Получение значения ячейки
def get_cell_value(worksheet, row, col):
    """
    Возвращает значение ячейки по номеру строки и столбца.
    """
    try:
        value = worksheet.cell(row, col).value
        return value
    except Exception as e:
        print(f"[sheets] Ошибка чтения ячейки ({row}, {col}): {e}")
        return None

# Запись значения в ячейку
def set_cell_value(worksheet, row, col, value):
    """
    Записывает значение в ячейку по номеру строки и столбца.
    """
    try:
        worksheet.update_cell(row, col, str(value))
        print(f"[sheets] Записано '{value}' в ячейку ({row}, {col}).")
        return True
    except Exception as e:
        print(f"[sheets] Ошибка записи в ячейку ({row}, {col}): {e}")
        return False

# Получение баланса ребёнка из столбца D (v0.2 - текущий баланс)
def get_child_balance(worksheet, row):
    """
    Возвращает текущий баланс ребёнка из столбца D (колонка 4).
    """
    # Текущий баланс находится в столбце D (4-й столбец)
    try:
        balance_cell = worksheet.cell(row, 4)  # D = 4
        raw_value = balance_cell.value
        
        if raw_value is None or raw_value == '':
            return 0
        
        # Преобразуем в число
        return int(float(raw_value)) if raw_value else 0
    except Exception as e:
        print(f"[sheets] Ошибка чтения баланса в строке {row}: {e}")
        return 0

# Запись chat_id в столбец ID (A) (v0.2 - перезаписывает даже если уже есть)
def save_chat_id(worksheet, row, chat_id):
    """
    Сохраняет chat_id пользователя в столбец A (ID) для указанной строки.
    Даже если там уже есть другой chat_id — ПЕРЕЗАПИСЫВАЕТ.
    """
    try:
        # Проверяем текущее значение
        current_value = worksheet.cell(row, 1).value
        if current_value and str(current_value) == str(chat_id):
            print(f"[sheets] Chat_id {chat_id} уже записан в строке {row}.")
            return True
            
        # Записываем новое значение
        worksheet.update_cell(row, 1, str(chat_id))
        print(f"[sheets] Записан chat_id {chat_id} в строку {row}.")
        return True
    except Exception as e:
        print(f"[sheets] Ошибка записи chat_id в строку {row}: {e}")
        return False

# Получение всех строк, требующих напоминания (использует AQ и AR)
def get_rows_for_reminder(worksheet):
    """
    Возвращает список кортежей (row, chat_id) для строк,
    где флаг напоминания (AQ) активен, а статус отправки (AR) пуст.
    Столбцы: AQ=43, AR=44
    """
    try:
        # Получаем все значения из столбцов: AQ (43) и AR (44), A (1)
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
        
        print(f"[sheets] Найдено {len(rows_to_notify)} строк для напоминания.")
        return rows_to_notify
    except Exception as e:
        print(f"[sheets] Ошибка при поиске строк для напоминания: {e}")
        return []

# Отметка о отправленном напоминании (ставит "да" в AR)
def mark_reminder_sent(worksheet, row):
    """
    Ставит отметку 'да' в столбце AR после отправки напоминания.
    AR = столбец 44
    """
    try:
        worksheet.update_cell(row, 44, "да")
        print(f"[sheets] Строка {row}: Отметка 'да' поставлена в AR.")
        return True
    except Exception as e:
        print(f"[sheets] Ошибка при установке отметки в строке {row}: {e}")
        return False

# Очистка отметки о отправленном напоминании (очищает AR)
def clear_reminder_sent(worksheet, row):
    """
    Очищает столбец AR (ставит пустую строку), если флаг напоминания снят.
    AR = столбец 44
    """
    try:
        worksheet.update_cell(row, 44, "")
        print(f"[sheets] Строка {row}: Отметка 'да' очищена из AR.")
        return True
    except Exception as e:
        print(f"[sheets] Ошибка при очистке отметки в строке {row}: {e}")
        return False

# Тестовая функция для проверки подключения
def test_connection():
    """
    Тестирует подключение к таблице и выводит первые 3 ФИО.
    """
    client = authorize_gsheets()
    if not client:
        return False
    sheet = get_sheet(client)
    if not sheet:
        return False
    try:
        names = sheet.col_values(2)[:3]  # Первые 3 ФИО из столбца B
        print(f"[sheets] Тест подключения: первые 3 ФИО — {names}")
        return True
    except Exception as e:
        print(f"[sheets] Ошибка теста: {e}")
        return False

# Новая функция v0.2: Получение всех детей, привязанных к chat_id
def get_children_by_chat_id(worksheet, chat_id):
    """
    Возвращает список строк (номера) всех детей, привязанных к указанному chat_id.
    """
    try:
        col_a = worksheet.col_values(1)  # столбец A (chat_id)
        children_rows = []
        for i, stored_chat_id in enumerate(col_a, start=1):
            if stored_chat_id and str(stored_chat_id) == str(chat_id):
                children_rows.append(i)
        print(f"[sheets] Найдено {len(children_rows)} детей для chat_id {chat_id}.")
        return children_rows
    except Exception as e:
        print(f"[sheets] Ошибка поиска детей по chat_id {chat_id}: {e}")
        return []

if __name__ == "__main__":
    # Запуск теста при прямом выполнении файла
    if test_connection():
        print("[sheets] Тест подключения к Google Таблице: УСПЕШНО")
    else:
        print("[sheets] Тест подключения к Google Таблице: ПРОВАЛ")