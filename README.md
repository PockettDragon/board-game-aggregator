# TableUp — MVP

TableUp помогает игрокам находить настольные игры и НРИ, мастерам — публиковать игровые сессии, а клубам и площадкам — показывать свои пространства. Репозиторий содержит пилотную версию для РУДН и Москвы.

## Возможности

- Мобильный React + TypeScript интерфейс для Telegram Mini App.
- Каталог предстоящих игр с серверными фильтрами (город, тип, клуб), постраничной загрузкой, детальной карточкой, записью и отменой записи.
- Поиск игроков по городу. В поиске виден только тот, кто сам включил «Показывать меня в поиске игроков» (по умолчанию выключено); Telegram ID никогда не показывается.
- Каталог клубов с демонстрационными площадками и числом предстоящих мероприятий.
- Создание и редактирование профиля; роли игрока, мастера и организатора.
- Создание мероприятий; создатель назначается организатором.
- FastAPI REST API, SQLAlchemy 2, миграции Alembic, SQLite (переход на PostgreSQL заложен: BigInteger для Telegram ID, JSON-колонки).
- Серверная проверка Telegram WebApp Init Data (HMAC и срок действия).
- Локальная авторизация для разработки, которая включается только явно и никогда не работает в production.
- Административные API: просмотр игр и пользователей, создание/изменение клубов, удаление мероприятий.
- Telegram-бот на aiogram 3 для запуска Mini App; организатор получает уведомление о записи в фоне, не задерживая ответ.
- Демонстрационные клубы, игры и участники (только если включён `SEED_DEMO_DATA`).

## Структура

- `frontend` — React, TypeScript, Vite, Tailwind CSS, Telegram Web Apps SDK. Код разделён на `components/`, `tabs/`, клиент API в `api.ts`.
- `backend/app` — FastAPI (`routers/`), Pydantic, SQLAlchemy, Alembic-миграции в `backend/alembic`, Telegram-бот.
- `backend/tests` — тесты API, авторизации, конфигурации и слоя данных (включая миграции). `frontend/src/*.test.*` — тесты клиента и компонентов.

## Требования

Windows 10/11 или Linux. Используйте Python 3.11 и Node.js 22 LTS версии 22.22.2 или новее с npm. Для Telegram Mini App нужен бот и публичный HTTPS-адрес frontend и backend.

## Запуск на Windows

Откройте PowerShell в корне репозитория.

### 1. Backend

```powershell
Copy-Item .env.example backend/.env
cd backend
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements-dev.txt
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

Swagger API: http://127.0.0.1:8000/docs. При запуске автоматически применяются миграции (`AUTO_MIGRATE=true`) и, если включён `SEED_DEMO_DATA`, создаются демонстрационные записи.

> `.env.example` включает режим разработки (`APP_ENV=development`, `DEV_AUTH_ENABLED=true`). Без `backend/.env` приложение считает себя production и откажется стартовать без `BOT_TOKEN` — это защита от случайного запуска с открытой dev-авторизацией.

### 2. Frontend

Во втором окне PowerShell из корня проекта:

```powershell
cd frontend
npm ci
npm run dev -- --host 127.0.0.1
```

Если в Windows отсутствует команда `py`, запустите `python -m venv .venv` после проверки, что `python --version` показывает 3.11.

Откройте http://127.0.0.1:5173. По умолчанию Vite обращается к API по адресу `http://127.0.0.1:8000` от имени тестового пользователя `100001`. Чтобы поменять эти параметры, задайте `VITE_API_URL` и `VITE_DEV_USER_ID` в `frontend/.env.local` и перезапустите Vite. В `backend/.env` задайте `CORS_ORIGINS` с адресом frontend целиком, включая схему и порт, если он отличается от стандартного.

### 3. Telegram-бот

В третьем окне PowerShell:

```powershell
cd backend
.\.venv\Scripts\Activate.ps1
python -m app.bot
```

Бот завершится с сообщением, если `BOT_TOKEN` или публичный HTTPS `WEBAPP_URL` не заданы. Сайт и API работают без бота.

## Запуск на Linux

Из корня репозитория запустите API:

```bash
cp .env.example backend/.env
cd backend
python3.11 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-dev.txt
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Во втором терминале из корня репозитория запустите frontend:

```bash
cd frontend
npm ci
npm run dev -- --host 127.0.0.1
```

Проверьте API командой `curl -fsS http://127.0.0.1:8000/api/health`. Интерфейс доступен по адресу http://127.0.0.1:5173. Результаты диагностики и порядок задач приведены в [BASELINE.md](docs/pilot/BASELINE.md).


## Миграции базы данных

Схема управляется Alembic. Новая база создаётся автоматически при старте API; вручную:

```powershell
cd backend
alembic upgrade head                      # применить миграции
alembic revision --autogenerate -m "..."  # создать миграцию после изменения моделей
alembic check                             # убедиться, что модели и миграции совпадают
```

Если у вас уже есть база, созданная старой версией (через `create_all`), выполните один раз `alembic stamp 0001`, затем `alembic upgrade head`. Миграция `0002` переводит `telegram_id` в BigInteger, `interests`/`games` в JSON и добавляет `users.discoverable` (у существующих пользователей он выключен).

## Подключение Telegram Mini App

1. В Telegram откройте @BotFather и выполните /newbot. Сохраните токен в `backend/.env` как `BOT_TOKEN`.
2. Разместите frontend на хостинге с HTTPS. Для локального теста внутри Telegram используйте HTTPS-туннель.
3. Установите `WEBAPP_URL` в `backend/.env` — публичный HTTPS URL frontend.
4. В @BotFather откройте настройки бота, создайте или настройте Main Mini App и укажите тот же HTTPS URL. Названия пунктов BotFather могут меняться.
5. Установите `VITE_API_URL` на публичный HTTPS URL backend; в `CORS_ORIGINS` добавьте origin frontend.
6. Перезапустите API и бота. `/start` отправит кнопку открытия TableUp.

SDK передаёт Telegram Init Data в заголовке `X-Telegram-Init-Data`. Backend проверяет HMAC-подпись токеном бота и свежесть `auth_date`. Клиентский Telegram ID не считается доверенным. Если Init Data устарели (приложение открыто дольше `TELEGRAM_AUTH_MAX_AGE`), клиент показывает экран «Сессия истекла» с кнопкой закрытия.

## Переменные окружения

| Переменная              | По умолчанию               | Назначение                                                                                   |
| ----------------------- | -------------------------- | -------------------------------------------------------------------------------------------- |
| `APP_ENV`               | `production`               | `development` или `production`. По умолчанию — безопасный production                         |
| `DATABASE_URL`          | `sqlite:///./tableup.db`   | SQLAlchemy URL                                                                               |
| `DEV_AUTH_ENABLED`      | `false`                    | локальная авторизация заголовком `X-Dev-User-Id`; работает только при `APP_ENV=development`  |
| `SEED_DEMO_DATA`        | `false`                    | создавать демо-клубы, игры и участников при старте                                           |
| `AUTO_MIGRATE`          | `true`                     | применять миграции Alembic при старте API                                                    |
| `TELEGRAM_AUTH_MAX_AGE` | `86400`                    | допустимый возраст Init Data в секундах                                                      |
| `BOT_TOKEN`             | —                          | токен BotFather, секрет; обязателен в production                                             |
| `ADMIN_TOKEN`           | —                          | секрет для административных API; в production не короче 16 символов                          |
| `WEBAPP_URL`            | —                          | HTTPS URL Mini App                                                                           |
| `CORS_ORIGINS`          | `http://localhost:5173,…`  | список разрешённых origin через запятую                                                      |
| `VITE_API_URL`          | `http://127.0.0.1:8000`    | адрес API для frontend                                                                       |
| `VITE_DEV_USER_ID`      | `100001`                   | тестовый ID для локального режима                                                            |

В production приложение не запустится, если `DEV_AUTH_ENABLED=true`, не заданы `BOT_TOKEN` или `ADMIN_TOKEN`, либо `ADMIN_TOKEN` короче 16 символов.

Для административных запросов передавайте `X-Admin-Token`. Если `ADMIN_TOKEN` не задан, доступ запрещён. Сгенерируйте секрет командой `python -c "import secrets; print(secrets.token_urlsafe(32))"` и задайте его в `backend/.env`. Никогда не коммитьте реальные токены: файл `.env` исключён через `.gitignore`.

## API

Списки (`/api/games`, `/api/users`, `/api/clubs`, админские списки) поддерживают `limit` (1–100, по умолчанию 50) и `offset`.

- `GET /api/health`
- `GET, PUT /api/me`
- `GET /api/users?city=Москва` — только игроки, разрешившие показ в поиске
- `GET /api/games?city=Москва&game_type=board&club_id=1&include_past=false`
- `GET /api/games/{id}`; `POST /api/games`
- `POST, DELETE /api/games/{id}/registrations` — запись на уже начавшуюся игру запрещена
- `GET /api/clubs`; `GET /api/clubs/{id}`
- `GET /api/admin/games`; `GET /api/admin/users`
- `POST, PUT /api/admin/clubs`; `DELETE /api/admin/games/{id}`

Все пользовательские маршруты требуют проверенной Telegram-авторизации либо включённого локального dev-режима.

Роль в профиле (`player`/`master`/`organizer`) — самоописание: никакие права доступа на неё не опираются. Административный доступ определяется только `ADMIN_TOKEN`.

## Проверки

Backend (из каталога `backend`, виртуальное окружение активировано):

```powershell
ruff check .
ruff format --check .
python -m pytest -q
alembic upgrade head; alembic check
```

Frontend (из каталога `frontend`):

```powershell
npm ci
npm run lint
npm run format:check
npm test
npm run build
```

GitHub Actions выполняет все эти проверки при push и pull request. `frontend/package-lock.json` должен быть закоммичен — CI использует `npm ci`.

## Ограничения MVP

Нет платежей, комиссий, подписок, отзывов, рейтингов, рекомендательной системы, бронирования помещений, синхронизации расписаний и собственного чата. Запись создаётся сразу; отдельного статуса подтверждения организатором пока нет. Уведомление сработает, только когда настроен `BOT_TOKEN` и организатор ранее открыл чат с ботом. Административный доступ — один общий секрет без полноценной системы ролей и отдельного UI. До публичного запуска необходимы модерация контента, rate limiting, резервное копирование БД, HTTPS, корректные домены и дополнительные security-проверки.

## Production-безопасность

Для production задайте `APP_ENV=production` (это значение по умолчанию), `BOT_TOKEN` и сильный `ADMIN_TOKEN`, храните секреты только в окружении и используйте HTTPS. `DEV_AUTH_ENABLED` должен оставаться `false`, демо-данные (`SEED_DEMO_DATA`) не включайте. Для PostgreSQL укажите `DATABASE_URL=postgresql+psycopg://…` (потребуется установить драйвер) и выполните `alembic upgrade head`.
