FROM python:3.13-alpine
RUN apk upgrade --no-cache \
    && (apk add --no-cache 'sqlite-libs>=3.54.1-r1' 'busybox>=1.38.0-r10' \
            'busybox-binsh>=1.38.0-r10' 'ssl_client>=1.38.0-r10' \
        || (printf '%s\n' '@security-fix https://dl-cdn.alpinelinux.org/alpine/edge/main' >> /etc/apk/repositories \
            && apk add --no-cache 'sqlite-libs@security-fix>=3.54.1-r1' 'busybox@security-fix>=1.38.0-r10' \
                'busybox-binsh@security-fix>=1.38.0-r10' 'ssl_client@security-fix>=1.38.0-r10')) \
    && apk add --no-cache smartmontools \
    && python -m pip uninstall -y pip setuptools wheel \
    && rm -rf /usr/local/lib/python3.13/ensurepip \
    && python -c "import importlib.util; assert importlib.util.find_spec('pip') is None"
RUN mkdir -p /data && chown 10001:10001 /data
WORKDIR /app
COPY security_center /app/security_center
COPY standalone /app/standalone
ARG SC_BUILD_SHA=unknown
ENV SC_BUILD_SHA=$SC_BUILD_SHA SC_VERSION=0.2.0-beta.6
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PYTHONPATH=/app
EXPOSE 8099
CMD ["python", "/app/standalone/start.py"]
