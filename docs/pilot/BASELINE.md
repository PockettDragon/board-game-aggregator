# TableUp. Базовая диагностика пилота

12 декабря 2026 г. Основание проверки — `feature/mvp` на `75a31120b4c206390369886c2df319c830172f21`. HEAD локальной копии и GitHub совпали. На GitHub `main` указывала на `ed1e61ab68fd6f34d958e07e3c4e6c91bd8edfdb`, `new` — на `3689ad59e1183a3bc5671832548d70b50f69a5e5`. Поиск merged PR вернул пустой список. В истории рабочей ветки уже были исправления CI, миграций и токена администратора. Базовый CI для этого SHA завершился успешно. [GitHub Actions](https://github.com/PockettDragon/board-game-aggregator/actions/runs/48311924904)

- `backend/app` — FastAPI 0.115.6, SQLAlchemy 2.0.36, Pydantic 2.9.2, aiogram 3.15.0. Прямые зависимости закреплены в `requirements.txt` и `requirements-dev.txt`. Тесты в `backend/tests`.
- `frontend` — React 18, TypeScript, Vite 6, Telegram Web Apps SDK. `package-lock.json` отслеживается, установка с `npm ci`.
- SQLite управляется Alembic 1.14.0. Единственная цепочка `0001 → 0002`. В `0002` добавлены BigInteger для Telegram ID, JSON для списков и закрытый по умолчанию поиск профиля (`discoverable=false`).
- На проверенном SHA среди отслеживаемых имён отсутствовали `.env` с рабочими значениями, базы и файлы ключей. Поиск по шаблонам приватных ключей, GitHub- и Telegram-токенов не дал совпадений. Проверка охватывала дерево HEAD и указанные шаблоны.

## Чистый запуск

Пошаговые команды для [Windows и Linux](../../README.md) используют Python 3.11, Node.js 22 LTS от 22.22.2, `pip install -r requirements-dev.txt` и `npm ci`. Требование Node следует из lock-файла, в частности из ограничения jsdom. На Windows подтверждена чистая установка 42 Python-пакетов через `uv venv --python 3.11 backend/.venv` и `uv pip install --python backend/.venv/Scripts/python.exe -r backend/requirements-dev.txt` (Python 3.11.9). CI базового SHA использовал Linux, Python 3.11 и Node 22.

В локальном режиме запускайте API и Vite на loopback. Backend читает `backend/.env` при запуске из `backend`. Vite читает переменные из своего окружения или `frontend/.env.local`. Для стандартных портов достаточно fallback `VITE_API_URL=http://127.0.0.1:8000` и разрешённых origin `http://localhost:5173,http://127.0.0.1:5173`. Для другого порта Vite укажите его origin в `CORS_ORIGINS`. Используйте отдельную SQLite и два синтетических ID.

## Результаты проверок

| Проверка | Статус | Команда и результат |
| --- | --- | --- |
| Установка frontend | PASS | `npm ci` из `frontend`, чистая установка подтверждена на Windows с Node.js 22.24.0 и npm 11.21.3 |
| Backend lint и формат | PASS | `ruff check .`, `ruff format --check .` из `backend`, 27 файлов проверены |
| Backend tests | PASS | `python -m pytest -q` из `backend`, 56 passed. Есть предупреждение Starlette о deprecated alias AnyIO |
| Чистая БД и соответствие моделей | PASS | `alembic upgrade head`, `alembic check` с новой SQLite, `No new upgrade operations detected`. Отдельно проверена автомиграция при старте Uvicorn |
| Обновление SQLite с данными | PASS | `python -m pytest -q tests/test_data_layer.py` входит в полный прогон. Зафиксировано сохранение пользователя, игры, записи, интересов и UTC при обновлении с 0001. Проверены downgrade до 0001 и base |
| Dev-авторизация по умолчанию | PASS | `tests/test_config.py` и `tests/test_auth.py` в полном прогоне. Production требует токены и запрещает dev auth, dev header также отклоняется в development при выключенном флаге |
| Frontend lint, тесты, сборка | PASS | `npm run lint`, `npm test` (29 passed), `npm run build` (TypeScript и Vite) |
| Frontend формат | PASS | `npm run format:check` из `frontend` после правки. До неё FAIL из-за стиля, CRLF и включения `dist/` после сборки |
| Живой HTTP smoke | PASS | `python -m uvicorn app.main:app --host 127.0.0.1 --port 8000` и `npm run dev -- --host 127.0.0.1` — команды запуска. В проверке использованы Uvicorn на порту 18000 и Vite на 15173, временная SQLite и HTTPX |
| Бот без настоящего токена | PASS | `python -m app.bot` в development с пустым `BOT_TOKEN` завершился с кодом 1 и сообщением о недостающем токене. Повторный запуск `app.bot.main()` с фиктивным токеном и mock `Dispatcher.start_polling` дошёл до polling и зарегистрировал два обработчика |
| npm audit | FAIL | `npm audit --audit-level=moderate` вернул 1 moderate и 2 critical в дереве dev-зависимостей Vitest. `npm audit --omit=dev` сообщил 0 уязвимостей |
| Реальный Telegram Mini App, клиент на устройстве | NOT RUN | Проверки выполнялись на loopback и с mock Telegram |
| PostgreSQL и production | NOT RUN | На этой стадии подтверждён локальный SQLite |

Для проверок backend установите `APP_ENV=development`, `DEV_AUTH_ENABLED=true`, `SEED_DEMO_DATA=false`, `AUTO_MIGRATE=false`, пустые `BOT_TOKEN` и `ADMIN_TOKEN`, временный `DATABASE_URL`. Для проверки автообновления включите `AUTO_MIGRATE=true` перед запуском. Windows PowerShell использует `$env:ИМЯ='значение'`, Linux — `export ИМЯ=значение`.

HTTP smoke подтвердил 200 от `GET /api/health` и Vite, передачу заданного `VITE_API_URL` в модуль клиента, preflight 200 с разрешённого origin и 400 с другого origin, 401 без заголовка авторизации. Два синтетических аккаунта создали профили через `PUT /api/me`. Организатор опубликовал встречу через `POST /api/games` (201), игрок увидел её в каталоге, записался (201) и отменил запись (200). Свободные места для игры на двоих изменились 2 → 1 → 2. Пользовательский флаг записи изменился false → true → false.

## Дефекты и порядок работ

| Приоритет | Наблюдение | Дальнейшая задача |
| --- | --- | --- |
| P0 | Есть последовательные тесты вместимости, дубликатов, отмены и целостности счётчика. Параллельная запись за последнее место, двойная отмена и запись одновременно с отменой встречи тестами пока не подтверждены. | 02 |
| P0 | Ввод и показ времени встречи во frontend зависят от часового пояса устройства. UTC round-trip на backend подтверждён. | 04–05. Явное время `Europe/Moscow` при вводе и показе |
| P0 | Уже проверяются Telegram HMAC и срок действия, закрытие dev auth в production, токен администратора и приватность поиска. После изменения ролей нужны тесты доступа к чужой встрече и чужим спискам участников. | 03–04 |
| P0 | Отмена записи удаляет строку. Факт явки и жизненный цикл встречи в текущей схеме отсутствуют. Уведомление о записи имеет тесты с mock. Для переноса, отмены встречи и повторов доставки нужны отдельные сценарии. | 02, затем 04, 06 и 07 |
| P1 | Audit dev-дерева выявил advisories в `@vitest/mocker` и `tinypool`. Предлагаемое обновление требует смены major Vitest. | 03. Обновить тестовый стек и прогнать CI |
| Исправлено в 01 | Prettier зависел от CRLF checkout и проверял выход сборки. TypeScript оставлял видимый в Git `tsconfig.tsbuildinfo`. | Prettier принимает формат строк checkout, исключает `dist/` и проверяется в CI. Git игнорирует `*.tsbuildinfo` |

### Места и миграции

Сейчас `POST /registrations` резервирует место условным обновлением `Game.reserved_count`, а ответ каталога считает `len(game.registrations)`. В 02 предлагается утвердить активные строки `Registration` как источник истины для занятых мест. Если `reserved_count` нужен для атомарного захвата, он должен быть производным от того же набора записей и обновляться в одной транзакции. API и интерфейс используют одинаковое определение активной записи. Старые строки можно перенести без вывода о фактической явке.

Миграции 02 начинаются после `0002` и задают контракты состояний и лимитов для 03–07. Любая последующая миграция строится поверх последнего принятого head. 03 фиксирует правила доступа, 04 добавляет управление встречами, 05 доводит сценарий игрока, 06 доставку Telegram, 07 явку и выгрузки. 08 можно готовить после 01, интегрировать после 02–07. 09 проводится после интеграции 01–08.

Перед закрытым пилотом владелец подтверждает правила вместимости и учёта офлайн-записей в 02, затем проверяет запуск Mini App через тестового бота на устройстве в 06/09. Production и реальные уведомления на этапе 01 не используются.
