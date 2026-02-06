# test_auth.py
from google.oauth2.service_account import Credentials
import gspread

CREDENTIALS_PATH = "credentials/credentials.json"
SPREADSHEET_ID = "1tJEfZ6Ejl_B1aldIW_gvABgt-Ea73XjGtkk4RyqQEO4"

scopes = ["https://www.googleapis.com/auth/spreadsheets"]
creds = Credentials.from_service_account_file(CREDENTIALS_PATH, scopes=scopes)
client = gspread.authorize(creds)

print("1. Авторизация прошла успешно")

# Пробуем открыть таблицу
spreadsheet = client.open_by_key(SPREADSHEET_ID)
print("2. Таблица открыта успешно")

# Пробуем получить список всех листов
worksheets = spreadsheet.worksheets()
print("3. Список листов:", [ws.title for ws in worksheets])

# Пробуем открыть конкретный лист
worksheet = spreadsheet.worksheet("2026_02")
print("4. Лист '2026_02' открыт успешно")

# Пробуем прочитать первую ячейку
value = worksheet.cell(1, 1).value
print(f"5. Первая ячейка (A1): '{value}'")