FROM alpine:latest

RUN apk add --no-cache python3 curl unzip ca-certificates

# Download latest xray-core
RUN set -ex && \
    ARCH=$(uname -m) && \
    case "$ARCH" in \
      x86_64)  XRAY_ARCH="64" ;; \
      aarch64) XRAY_ARCH="arm64-v8a" ;; \
      armv7l)  XRAY_ARCH="arm32-v7a" ;; \
      *)       echo "Unsupported arch: $ARCH" && exit 1 ;; \
    esac && \
    curl -sL "https://github.com/XTLS/Xray-core/releases/latest/download/Xray-linux-${XRAY_ARCH}.zip" \
         -o /tmp/xray.zip && \
    mkdir -p /usr/local/share/xray /etc/xray && \
    unzip /tmp/xray.zip xray geoip.dat geosite.dat -d /tmp/xray-bin && \
    mv /tmp/xray-bin/xray       /usr/local/bin/xray && \
    mv /tmp/xray-bin/geoip.dat  /usr/local/share/xray/ && \
    mv /tmp/xray-bin/geosite.dat /usr/local/share/xray/ && \
    chmod +x /usr/local/bin/xray && \
    rm -rf /tmp/xray.zip /tmp/xray-bin

COPY entrypoint.sh /entrypoint.sh
COPY parse_sub.py  /parse_sub.py
RUN chmod +x /entrypoint.sh

# --- Configurable via environment ---
# SUB_URL     — subscription URL (base64-encoded VLESS links)
# VLESS_URI   — direct vless:// URI (alternative to SUB_URL)
# SOCKS_PORT  — SOCKS5 listen port (default 1080)
# SERVER_INDEX— which server from subscription (default 0)
# LOG_LEVEL   — xray log level: debug|info|warning|error|none (default warning)
ENV SUB_URL=""
ENV VLESS_URI=""
ENV SOCKS_PORT=1080
ENV SERVER_INDEX=0
ENV LOG_LEVEL=warning

EXPOSE 1080

ENTRYPOINT ["/entrypoint.sh"]
