#!/bin/sh
set -eu

CERT_DIR="/etc/nginx/certs"
CERT_FILE="${CERT_DIR}/fullchain.pem"
KEY_FILE="${CERT_DIR}/privkey.pem"
APP_ENV_NORM="$(printf '%s' "${APP_ENV:-development}" | tr '[:upper:]' '[:lower:]')"
HTTPS_PORT="${WEB_HTTPS_PORT:-8443}"

if [ ! -s "$CERT_FILE" ] || [ ! -s "$KEY_FILE" ]; then
    if [ "$APP_ENV_NORM" = "production" ] && [ "${TLS_ALLOW_SELF_SIGNED:-false}" != "true" ]; then
        echo "ERROR: En produccion debe montar certificados TLS validos en ${CERT_DIR}/fullchain.pem y privkey.pem." >&2
        exit 1
    fi
    echo "Generando certificado TLS autofirmado temporal para entorno ${APP_ENV_NORM}..."
    openssl req -x509 -newkey rsa:2048 -nodes -days 365 \
        -keyout "$KEY_FILE" -out "$CERT_FILE" \
        -subj "/CN=localhost/O=HealthSync" \
        -addext "subjectAltName=DNS:localhost,DNS:web,DNS:host.docker.internal,IP:127.0.0.1" \
        >/dev/null 2>&1
    chmod 600 "$KEY_FILE"
fi

if [ "$HTTPS_PORT" = "443" ]; then
    cp /etc/nginx/conf.d/tls.conf.template /etc/nginx/conf.d/default.conf
else
    sed "s|return 301 https://\$host\$request_uri;|return 301 https://\$host:${HTTPS_PORT}\$request_uri;|g" \
        /etc/nginx/conf.d/tls.conf.template > /etc/nginx/conf.d/default.conf
fi

exec nginx -g "daemon off;"
