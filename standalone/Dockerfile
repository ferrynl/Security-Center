FROM python:3.13-alpine3.25 AS busybox-backport
ARG BUILD_BUSYBOX_BACKPORT=0
ENV ABUILD_USERDIR=/build/abuild-keys
RUN mkdir /patched \
    && if [ "$BUILD_BUSYBOX_BACKPORT" = "1" ]; then \
        apk add --no-cache alpine-sdk curl \
        && curl -fsSL https://codeload.github.com/alpinelinux/aports/tar.gz/1310529351cb5d3ebfaa69175cc0a5eff35b7e37 -o /tmp/aports.tar.gz \
        && echo 'e80fe650eb86076d6947c4734cd4a7335d0fadd38d085a931c6b7c9dc5fe7b18  /tmp/aports.tar.gz' | sha256sum -c - \
        && mkdir -p /build/main \
        && tar -xzf /tmp/aports.tar.gz -C /build/main --strip-components=2 \
            aports-1310529351cb5d3ebfaa69175cc0a5eff35b7e37/main/busybox \
        && cd /build/main/busybox \
        && abuild-keygen -an \
        && cp /build/abuild-keys/*.rsa.pub /etc/apk/keys/ \
        && apk update \
        && SUDO_APK=apk REPODEST=/packages abuild -Fr \
        && mkdir /patched/keys \
        && cp /build/abuild-keys/*.rsa.pub /patched/keys/ \
        && find /packages -type f \( -name busybox-1.38.0-r10.apk \
            -o -name busybox-binsh-1.38.0-r10.apk -o -name ssl_client-1.38.0-r10.apk \) \
            -exec cp '{}' /patched/ ';'; \
    fi

FROM python:3.13-alpine3.25
RUN --mount=from=busybox-backport,source=/patched,target=/patched,ro \
    apk upgrade --no-cache \
    && (apk add --no-cache 'sqlite-libs>=3.54.1-r1' 'musl>=1.2.6-r6' 'musl-utils>=1.2.6-r6' \
        || (printf '%s\n' '@security-fix https://dl-cdn.alpinelinux.org/alpine/edge/main' >> /etc/apk/repositories \
            && apk add --no-cache 'sqlite-libs@security-fix>=3.54.1-r1' 'musl@security-fix>=1.2.6-r6' 'musl-utils@security-fix>=1.2.6-r6')) \
    && apk add --no-cache smartmontools \
    && if [ -d /patched/keys ]; then \
        set -- /patched/keys/*.rsa.pub \
        && cp "$1" /etc/apk/keys/ \
        && apk add --no-cache /patched/busybox-1.38.0-r10.apk /patched/busybox-binsh-1.38.0-r10.apk /patched/ssl_client-1.38.0-r10.apk \
        && rm "/etc/apk/keys/${1##*/}"; \
       else \
        apk add --no-cache 'busybox>=1.38.0-r10' 'busybox-binsh>=1.38.0-r10' 'ssl_client>=1.38.0-r10'; \
       fi \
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
