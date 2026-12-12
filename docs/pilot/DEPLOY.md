# Установка закрытого стенда

Выполняет владелец на согласованной Ubuntu/Debian ВМ. При бюджете 0 ₽ запросить постоянную ВМ клуба или РУДН в РФ. Минимальный эксперимент — 1 vCPU, 1 ГБ, 10 ГБ постоянного SSD, IPv4. Сумма лимитов приложений 768 МиБ, ОС и Docker требуют запаса. Цель 2 vCPU и 2–4 ГБ. Лимиты и 30% CPU проверить на конкретной ВМ. PostgreSQL требует отдельного теста и ресурсов.

Для Cloud.ru Evolution до создания ресурсов подтвердить право на бонусы, сумму (в ТЗ ориентир 4000), покрытие диска, IP и ВМ 1 vCPU/2 ГБ, окончание гранта и отсутствие автосписаний. Вариант с обязательным пополнением, включая описанный в ТЗ Рег.облако, исключить при нулевом бюджете. Дата окончания неизвестна, до её записи и подтверждения расходов запуск блокирован. В журнал вне Git внести провайдера, владельца, лимит, дату окончания, даты проверок за 14, 7 и 2 дня. Инструкции выхода в RUNBOOK.md.

## Подготовка

1. Владелец заводит оператора с SSH-ключом ed25519. Проверить отпечаток через независимый канал и второй вход перед отключением парольного доступа. Ограничить SSH адресом оператора, открыть извне только TCP 80/443 для сайта. Установить Docker Engine и Compose v2 из утверждённого репозитория. Доступ к Docker равнозначен административному. Проверить внешнюю фильтрацию у провайдера, публикации Docker могут обходить UFW. Не открывать 8000 и БД.
2. Указать A согласованного имени на ВМ. AAAA только с работающим IPv6. Caddy получает и продлевает TLS через публичные порты, хранит ключи в certs. Без домена можно исследовать бесплатный короткоживущий IP-сертификат с отдельным ACME-клиентом и автопродлением. Этот шаблон рассчитан на DNS. Проверить публичное доверие и приём IP-URL BotFather до выбора варианта.
3. На доверенной машине с Docker и чистым checkout утверждённого SHA выполнить команды ниже. Сборка вне слабого сервера, архитектура CPU должна совпадать. Не копировать .env из разработки.

```bash
git rev-parse HEAD
git status --short
export RELEASE=$(git rev-parse HEAD)
export VITE_MINI_APP_URL=https://t.me/EXAMPLE_BOT/EXAMPLE_APP
docker build --target api -t tableup-api:$RELEASE .
docker build --target web --build-arg VITE_MINI_APP_URL -t tableup-web:$RELEASE .
docker save tableup-api:$RELEASE tableup-web:$RELEASE | gzip > /tmp/tableup-$RELEASE.tar.gz
sha256sum /tmp/tableup-$RELEASE.tar.gz
scp /tmp/tableup-$RELEASE.tar.gz operator@HOST:/opt/tableup/
```

Перенести также compose.yaml, deploy/.env.example и deploy/backup.sh из того же SHA. CI проверяет оба образа без загрузки в реестр. На ВМ сверить хеш. В каталоге /opt/tableup с доступом только оператора установить age, curl, openssl и cron. Пример команд для уполномоченного оператора с правом установки.

```bash
sudo apt-get update
sudo apt-get install age curl openssl cron
cd /opt/tableup
umask 077
cp -n deploy/.env.example deploy/.env
chmod 600 deploy/.env
editor deploy/.env
docker load -i tableup-APPROVED_SHA.tar.gz
dc() { docker compose --env-file deploy/.env "$@"; }
dc config --quiet
# При обновлении сначала резервная копия и остановка по RUNBOOK.md
dc run --rm --no-deps migrate
dc up -d --no-build --wait
dc ps
curl -fsS https://pilot.example.org/api/health
curl -fsS https://pilot.example.org/api/ready
docker stats --no-stream
df -h
```

В deploy/.env заменить RELEASE на утверждённый SHA, SITE_HOST на имя без схемы, WEBAPP_URL и CORS_ORIGINS на один HTTPS origin. Задать BOT_TOKEN, случайный ADMIN_TOKEN (32 случайных байта в hex), версии и HTTPS-ссылки на утверждённые правила, приватность, жалобы и при необходимости согласие. Не выводить docker compose config без --quiet. Пример VITE_MINI_APP_URL задаётся при сборке, изменение требует пересборки. В браузере проверить, что запросы уходят на /api того же origin. SQLite находится в именованном томе state, один worker Uvicorn, один polling и один процесс доставки. Миграции только выделенной командой. Для резервного копирования используется SQLite из примера.

В BotFather настроить тестового бота, Main Mini App или short name и тот же HTTPS URL. Проверить исходящую сеть командой curl -IsS https://api.telegram.org/ без токена, затем /start, кнопку, разрешение на сообщения и ссылку ?startapp=g123_rudn с существующим ID. Проверить сообщение после переноса и отмены на согласованных тестовых аккаунтах. До прохождения чек-листа не приглашать игроков.
