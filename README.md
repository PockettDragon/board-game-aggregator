# TableUp — MVP

TableUp помогает игрокам находить настольные игры и НРИ, мастерам — публиковать игровые сессии, а клубам и площадкам — показывать свои пространства. Репозиторий содержит пилотную версию для РУДН и Москвы.

## Возможности

- Мобильный React + TypeScript интерфейс для Telegram Mini App.
- Каталог игр с фильтрами по городу и типу, детальная карточка, запись и отмена записи.
- Поиск игроков по городу; публичный профиль без показа Telegram ID.
- Каталог клубов с демонстрационными площадками.
- Создание и редактирование профиля; роли игрока, мастера и организатора.
- Создание мероприятий; создатель назначается организатором.
- FastAPI REST API, SQLAlchemy 2 и SQLite. Слой данных изолирован через SQLAlchemy для будущего перехода на PostgreSQL.
- Серверная проверка Telegram WebApp Init Data (HMAC и срок действия).
- Локальная авторизация для разработки, автоматически отключаемая в production.
- Административные API: просмотр игр и пользователей, создание/изменение клубов, удаление мероприятий.
- Telegram-бот на aiogram 3 для запуска Mini App и уведомления организатора о записи.
- Демонстрационные клубы и мероприятия при первом запуске.

## Структура

- frontend — React, TypeScript, Vite, Tailwind CSS, Telegram Web Apps SDK.
- backend/app — FastAPI, Pydantic, SQLAlchemy, SQLite и Telegram-бот.
- backend/tests — API-тесты профиля, создания игры, записи, дублей и ограничения вместимости.

## Требования

Windows 10/11, Python 3.11+, Node.js 20+ и npm. Для Telegram Mini App нужен бот и публичный HTTPS-адрес frontend и backend.

## Запуск на Windows

Откройте PowerShell в корне репозитория.

### 1. Backend

~~~powershell
Copy-Item .env.example backend/.env
cd backend
py -3 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
~~~

Swagger API: http://127.0.0.1:8000/docs. При первом запуске автоматически создаются SQLite база и демонстрационные записи.

### 2. Frontend

Во втором окне PowerShell из корня проекта:

~~~powershell
cd frontend
npm install
npm run dev
~~~

Откройте http://localhost:5173. Локально используется тестовый пользователь из VITE_DEV_USER_ID.

### 3. Telegram-бот

В третьем окне PowerShell:

~~~powershell
cd backend
.\.venv\Scripts\Activate.ps1
python -m app.bot
~~~

Бот завершится с сообщением, если BOT_TOKEN или публичный HTTPS WEBAPP_URL не заданы. Сайт и API работают без бота.

## Подключение Telegram Mini App

1. В Telegram откройте @BotFather и выполните /newbot. Сохраните токен в backend/.env как BOT_TOKEN.
2. Разместите frontend на хостинге с HTTPS. Для локального теста внутри Telegram используйте HTTPS-туннель.
3. Установите WEBAPP_URL в backend/.env — публичный HTTPS URL frontend.
4. В @BotFather откройте настройки бота, создайте или настройте Main Mini App и укажите тот же HTTPS URL. Названия пунктов BotFather могут меняться.
5. Установите VITE_API_URL на публичный HTTPS URL backend; в CORS_ORIGINS добавьте origin frontend.
6. Перезапустите API и бота. /start отправит кнопку открытия TableUp.

SDK передаёт Telegram Init Data в заголовке X-Telegram-Init-Data. Backend проверяет HMAC-подпись токеном бота и свежесть auth_date. Клиентский Telegram ID не считается доверенным.

## Переменные окружения

| Переменная | Назначение |
|---|---|
| APP_ENV | development или production |
| DATABASE_URL | SQLAlchemy URL; по умолчанию SQLite |
| DEV_AUTH_ENABLED | локальная авторизация; должна быть false в production |
| TELEGRAM_AUTH_MAX_AGE | допустимый возраст Init Data в секундах |
| BOT_TOKEN | токен BotFather, секрет |
| ADMIN_TOKEN | секрет для административных API |
| WEBAPP_URL | HTTPS URL Mini App |
| CORS_ORIGINS | список разрешённых origin через запятую |
| VITE_API_URL | адрес API для frontend |
| VITE_DEV_USER_ID | тестовый ID для локального режима |

Для административных запросов передавайте X-Admin-Token. Если ADMIN_TOKEN не задан, доступ запрещён. Сгенерируйте случайный секрет командой python -c "import secrets; print(secrets.token_urlsafe(32))" и задайте его в backend/.env. Никогда не коммитьте реальные токены: файл .env исключён через .gitignore.

## API

- GET /api/health
- GET, PUT /api/me
- GET /api/users?city=Москва
- GET /api/games?city=Москва&game_type=board
- GET /api/games/{id}; POST /api/games
- POST, DELETE /api/games/{id}/registrations
- GET /api/clubs; GET /api/clubs/{id}
- GET /api/admin/games; GET /api/admin/users
- POST, PUT /api/admin/clubs; DELETE /api/admin/games/{id}

Все пользовательские маршруты требуют проверенной Telegram-авторизации либо включённого локального dev-режима.

## Проверки

Backend:

~~~powershell
cd backend
.\.venv\Scripts\Activate.ps1
python -m pytest -q
~~~

Frontend:

~~~powershell
cd frontend
npm install
npm run build
~~~

GitHub Actions настроен на запуск pytest и production-сборки frontend при push и pull request.

## Ограничения MVP

Нет платежей, комиссий, подписок, отзывов, рейтингов, рекомендательной системы, бронирования помещений, синхронизации расписаний и собственного чата. Запись создаётся сразу; отдельного статуса подтверждения организатором пока нет. Уведомление сработает, только когда настроен BOT_TOKEN и организатор ранее открыл чат с ботом. Административный доступ — один общий секрет без полноценной системы ролей и отдельного UI. До публичного запуска необходимы модерация контента, rate limiting, резервное копирование БД, HTTPS, корректные домены и дополнительные security-проверки.

## Production-безопасность

Для production установите APP_ENV=production и DEV_AUTH_ENABLED=false, задайте сильный ADMIN_TOKEN, храните секреты только в окружении и используйте HTTPS. Не используйте dev-заголовок авторизации на публичном сервере.
