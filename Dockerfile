FROM node:22-alpine AS web-builder
WORKDIR /app/web
COPY web/package.json web/package-lock.json ./
RUN npm ci
COPY web/ ./
RUN npm run build

FROM python:3.12-slim
WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONPATH=/app/src \
    HOST=0.0.0.0 \
    PORT=8047
COPY src/ /app/src/
COPY scripts/ /app/scripts/
COPY --from=web-builder /app/web/dist /app/web/dist
EXPOSE 8047
CMD ["python", "-m", "switchboard.server"]
