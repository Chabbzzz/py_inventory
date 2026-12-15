FROM node:22.24.0-bookworm-slim AS node

FROM python:3.12-slim-bookworm

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PORT=3000

WORKDIR /app
RUN apt-get update && apt-get install -y --no-install-recommends \
    ca-certificates curl unzip libatomic1 libstdc++6 && rm -rf /var/lib/apt/lists/*

# Reflex 0.11 compiles its frontend with Node 22.22+ and npm.
# Keep Node in the final image because `reflex run --env prod` also compiles on startup.
COPY --from=node /usr/local/bin/node /usr/local/bin/node
COPY --from=node /usr/local/lib/node_modules /usr/local/lib/node_modules
RUN ln -s /usr/local/lib/node_modules/npm/bin/npm-cli.js /usr/local/bin/npm \
    && node --version \
    && npm --version

COPY requirements.txt ./
RUN python -m pip install --upgrade pip && python -m pip install -r requirements.txt
COPY . .
RUN mkdir -p /app/assets/product_images \
    && python -m reflex export --frontend-only \
    && rm -f frontend.zip

EXPOSE 3000
CMD ["sh", "-c", "exec python -m reflex run --env prod --frontend-port ${PORT}"]
