# syntax=docker/dockerfile:1
# Client web statique : image nginx non root (nginx-unprivileged), port 8080.
FROM nginxinc/nginx-unprivileged:1.27-alpine

COPY docker/web/nginx.conf /etc/nginx/conf.d/default.conf
COPY web/ /usr/share/nginx/html/

EXPOSE 8080

HEALTHCHECK --interval=30s --timeout=3s --retries=3 \
    CMD wget -q -O /dev/null http://127.0.0.1:8080/healthz || exit 1
