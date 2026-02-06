import os
import json

# Токен Telegram бота (будет установлен в Render)
TELEGRAM_BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")
if not TELEGRAM_BOT_TOKEN:
    raise ValueError("Ошибка: TELEGRAM_BOT_TOKEN не задан в переменных окружения.")

# ID Google таблицы
SPREADSHEET_ID = os.getenv("SPREADSHEET_ID", "1tJEfZ6Ejl_B1aldIW_gvABgt-Ea73XjGtkk4RyqQEO4")

# Название листа
SHEET_NAME = os.getenv("SHEET_NAME", "2026_02")

# Время отправки напоминаний (UTC)
REMINDER_TIME_UTC = os.getenv("REMINDER_TIME_UTC", "17:00")

# Получаем credentials из переменной окружения
CREDENTIALS_JSON = None
credentials_json_str = os.getenv("GOOGLE_CREDENTIALS_JSON")
if credentials_json_str:
    try:
        CREDENTIALS_JSON = json.loads(credentials_json_str)
    except json.JSONDecodeError as e:
        print(f"Ошибка парсинга GOOGLE_CREDENTIALS_JSON: {e}")
        CREDENTIALS_JSON = None
else:
    print("Предупреждение: GOOGLE_CREDENTIALS_JSON не задан.")

# Путь для сохранения credentials (если нужно файлом)
CREDENTIALS_PATH = "/tmp/credentials.json"
if CREDENTIALS_JSON:
    # Сохраняем JSON во временный файл для gspread
    with open(CREDENTIALS_PATH, "w") as f:
        json.dump(CREDENTIALS_JSON, f)
    print(f"Credentials сохранены в {CREDENTIALS_PATH}")
else:
    print("Ошибка: credentials Google не загружены.")