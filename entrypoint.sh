#!/bin/sh
set -e

SOCKS_PORT="${SOCKS_PORT:-1080}"
SERVER_INDEX="${SERVER_INDEX:-0}"
LOG_LEVEL="${LOG_LEVEL:-warning}"

mkdir -p /etc/xray

# Determine source: direct URI or subscription URL
if [ -n "$VLESS_URI" ]; then
    echo "[entrypoint] Using direct VLESS URI"
    python3 /parse_sub.py - "$SOCKS_PORT" "$SERVER_INDEX" "$LOG_LEVEL" "$VLESS_URI" \
        > /etc/xray/config.json
elif [ -n "$SUB_URL" ]; then
    echo "[entrypoint] Fetching subscription: $SUB_URL"
    python3 /parse_sub.py "$SUB_URL" "$SOCKS_PORT" "$SERVER_INDEX" "$LOG_LEVEL" \
        > /etc/xray/config.json
else
    echo "ERROR: Set SUB_URL or VLESS_URI environment variable"
    exit 1
fi

echo "[entrypoint] Starting xray — SOCKS5 on 0.0.0.0:${SOCKS_PORT}"
exec /usr/local/bin/xray run -c /etc/xray/config.json
