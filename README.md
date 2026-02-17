# xray-in-docker

VLESS-клиент на базе [Xray-core](https://github.com/XTLS/Xray-core) в Docker-контейнере.
Поднимает SOCKS5-прокси, к которому можно подключаться из других контейнеров или с хоста.

Поддерживает VLESS + Reality, XHTTP, WebSocket, gRPC, TCP, kCP.

## Быстрый старт

```bash
docker run -d \
  --name xray-client \
  --restart unless-stopped \
  -e SUB_URL="https://example.com/sub/your-token" \
  -p 1080:1080 \
  xray-client
```

Проверка:

```bash
curl -x socks5h://127.0.0.1:1080 https://ifconfig.me
```

## Сборка образа

```bash
git clone <repo-url> && cd xray-in-docker
docker build -t xray-client .
```

## Переменные окружения

| Переменная     | Описание                                     | По умолчанию |
|----------------|----------------------------------------------|--------------|
| `SUB_URL`      | URL подписки (base64-encoded VLESS-ссылки)   | —            |
| `VLESS_URI`    | Прямой `vless://...` URI (альтернатива `SUB_URL`) | —       |
| `SOCKS_PORT`   | Порт SOCKS5-прокси                           | `1080`       |
| `SERVER_INDEX` | Индекс сервера из подписки (с нуля)          | `0`          |
| `LOG_LEVEL`    | Уровень логов: `debug`, `info`, `warning`, `error`, `none` | `warning` |

Обязательно указать **одну** из двух: `SUB_URL` или `VLESS_URI`.

## Docker Compose

Создайте `.env` файл (см. `.env.example`):

```env
SUB_URL=https://example.com/sub/your-token
SOCKS_PORT=1080
```

Запуск:

```bash
docker compose up -d
```

## Использование из другого контейнера

```yaml
services:
  xray-client:
    build: .
    environment:
      SUB_URL: "${SUB_URL}"
    ports:
      - "1080:1080"

  app:
    image: curlimages/curl
    depends_on:
      - xray-client
    command: ["curl", "--proxy", "socks5h://xray-client:1080", "https://ifconfig.me"]
```

В приложении используйте адрес прокси:

```
socks5h://xray-client:1080
```

Или через переменные окружения:

```yaml
environment:
  ALL_PROXY: "socks5h://xray-client:1080"
  HTTPS_PROXY: "socks5h://xray-client:1080"
```

## Нестандартный порт

```bash
docker run -d \
  --name xray-client \
  -e SUB_URL="https://example.com/sub/token" \
  -e SOCKS_PORT=9050 \
  -p 9050:9050 \
  xray-client
```

## Прямой VLESS URI (без подписки)

```bash
docker run -d \
  --name xray-client \
  -e VLESS_URI="vless://uuid@server:port?encryption=none&type=tcp&security=reality&sni=example.com&pbk=KEY&sid=ID&fp=chrome#name" \
  -p 1080:1080 \
  xray-client
```

## Логи

```bash
docker logs -f xray-client
```

Для подробной диагностики задайте `LOG_LEVEL=debug`.

## Структура проекта

```
.
├── Dockerfile        # Alpine + Xray-core + Python 3
├── entrypoint.sh     # Точка входа: получение конфига, запуск xray
├── parse_sub.py      # Парсинг подписки / VLESS URI → JSON-конфиг xray
├── docker-compose.yml
├── .env.example
└── README.md
```
