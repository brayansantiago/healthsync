FROM node:24-alpine AS construccion
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY . .
RUN npm run build

FROM nginx:1.30-alpine
RUN apk add --no-cache openssl \
    && mkdir -p /etc/nginx/certs \
    && sed -i 's|pid .*;|pid /tmp/nginx.pid;|g' /etc/nginx/nginx.conf \
    && sed -i '/^user /d' /etc/nginx/nginx.conf \
    && chown -R nginx:nginx /var/cache/nginx /var/log/nginx /etc/nginx/conf.d /etc/nginx/certs /usr/share/nginx/html
COPY --chown=nginx:nginx nginx.tls.conf /etc/nginx/conf.d/tls.conf.template
COPY --chown=nginx:nginx nginx.tls.conf /etc/nginx/conf.d/default.conf
COPY --chown=nginx:nginx --from=construccion /app/dist /usr/share/nginx/html
COPY --chown=nginx:nginx entrypoint.sh /usr/local/bin/entrypoint.sh
RUN sed -i 's/\r$//' /usr/local/bin/entrypoint.sh && chmod 755 /usr/local/bin/entrypoint.sh
USER nginx
EXPOSE 8080 8443
ENTRYPOINT ["/usr/local/bin/entrypoint.sh"]
