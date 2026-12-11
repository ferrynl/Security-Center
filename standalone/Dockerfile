FROM python:3.13-alpine
WORKDIR /app
COPY security_center /app/security_center
COPY standalone /app/standalone
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PYTHONPATH=/app
USER 10001:10001
EXPOSE 8099
CMD ["python", "/app/standalone/server.py"]
