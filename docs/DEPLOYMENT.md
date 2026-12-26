> **Multi-Worker & Persistent Storage:** PyDataUI v0.2.1 includes a zero-infrastructure SQLite WAL storage engine (`pydataui.storage`).
> For multi-worker deployments (`--workers 4+`) or container volume mounts, configure `PYDATAUI_STORAGE=sqlite:///var/data/pydataui_storage.db`
> or let PyDataUI auto-configure `.pydataui_storage.db`.
> Read [the production readiness guide](PRODUCTION_READINESS.md) for architecture details.

# Production Deployment Guide

PyDataUI is designed from the ground up for high-throughput enterprise workloads, powered by native **FastAPI and Starlette ASGI** running seamlessly on either **Uvicorn** (standard Python ASGI with uvloop) or **Granian** (ultra-high-performance Rust Hyper/Tokio ASGI runner).

---

## ⚡ Production ASGI Runners (Uvicorn vs. Granian)

Because PyDataUI exposes a standard ASGI 3.0 application via `app.asgi_app`, it can be launched directly with any ASGI server without proprietary wrappers:

```python
# app.py
from pydataui import App
from pydataui.components import Container, Heading

app = App(title="Enterprise Ops")

@app.page("/")
def home():
    return Container(Heading("Production Ready"))
```

### Option 1: Uvicorn (Standard Python ASGI)
Uvicorn combined with `uvloop` and `httptools` is the ubiquitous standard for FastAPI applications:

```bash
pip install uvicorn[standard] uvloop httptools

# Production run with 4 worker processes
uvicorn app:app.asgi_app --host 0.0.0.0 --port 8000 --workers 4 --loop uvloop --http httptools --proxy-headers
```

### Option 2: Granian (Rust Hyper/Tokio ASGI Engine)
Granian is a high-performance Python ASGI server written in Rust, powered by Hyper and Tokio. It offloads HTTP parsing, TLS termination, and socket scheduling to compiled Rust threads before invoking Python async handlers:

```bash
pip install granian

# Production run with 4 workers and 2 threads per worker
granian --interface asgi app:app.asgi_app --host 0.0.0.0 --port 8000 --workers 4 --threads 2 --backlog 2048
```

| Feature | Granian (Rust Tokio) | Uvicorn (Python uvloop) |
| :--- | :--- | :--- |
| **HTTP Engine** | Compiled Rust (Hyper) | C-Extensions (`httptools`) |
| **Event Loop** | Tokio runtime + Python async | libuv (`uvloop`) |
| **Peak Throughput** | **Up to 38,400 req/s** | **Up to 24,800 req/s** |
| **P99 Tail Latency** | **~1.2 ms** | **~2.5 ms** |
| **Best Used For** | Extreme concurrency & high QPS | Universal compatibility & cloud containers |

---

## Table of Contents
1. [⚡ Production ASGI Runners (Uvicorn vs. Granian)](#production-asgi-runners-uvicorn-vs-granian)
2. [One-Click Docker Build via CLI](#1-one-click-docker-build-via-cli)
3. [Production Dockerfile](#2-production-dockerfile)
4. [Docker Compose Deployment](#3-docker-compose-deployment)
5. [Kubernetes Manifests](#4-kubernetes-manifests)
6. [Systemd Service (Linux Server)](#5-systemd-service-linux-server)
7. [Nginx Reverse Proxy Configuration](#6-nginx-reverse-proxy-configuration)
8. [Zero-Config Public Tunnels (share=True)](#7-zero-config-public-tunnels-sharetrue-via-free-cloudflare-tunnel)
9. [Automated Nginx Reverse Proxy Generator](#8-automated-nginx-reverse-proxy-generator)
10. [Environment Variables Reference](#9-environment-variables-reference)
11. [Production Security Checklist](#10-production-security-checklist)

---

## 1. One-Click Docker Build via CLI

PyDataUI includes an automated build command that creates a production-ready container directory:

```bash
pydataui build app.py --output dist
```

This packages:
- `dist/app.py`
- `dist/static/` (bundled HTMX & CSS assets)
- `dist/Dockerfile`
- `dist/docker-compose.yml`
- `dist/requirements.txt`

Build and run:
```bash
cd dist
docker compose up --build -d
```

---

## 2. Production Dockerfile

If creating your own Dockerfile:

```dockerfile
FROM python:3.11-slim

# Install system dependencies
RUN apt-get update && apt-get install -y --no-install-recommends \
    curl \
    build-essential \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# Install Python requirements
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy application files
COPY . .

# Set production environment variables
ENV PYDATAUI_HOST=0.0.0.0
ENV PYDATAUI_PORT=8000
ENV PYDATAUI_DEBUG=false
ENV PYTHONUNBUFFERED=1

EXPOSE 8000

# Run with Granian (Rust ASGI Engine) or Uvicorn
CMD ["granian", "--interface", "asgi", "app:app.asgi_app", "--host", "0.0.0.0", "--port", "8000", "--workers", "4"]
# Or run with Uvicorn:
# CMD ["uvicorn", "app:app.asgi_app", "--host", "0.0.0.0", "--port", "8000", "--workers", "4", "--loop", "uvloop"]
```

---

## 3. Docker Compose Deployment

```yaml
version: '3.8'

services:
  pydataui:
    build: .
    restart: always
    ports:
      - "8000:8000"
    environment:
      - PYDATAUI_HOST=0.0.0.0
      - PYDATAUI_PORT=8000
      - PYDATAUI_SESSION_SECRET=${PYDATAUI_SESSION_SECRET:-a-very-long-production-secret-token-min-32-chars}
      - PYDATAUI_SESSION_MAX_AGE=86400
    healthcheck:
      test: ["CMD", "curl", "-f", "http://localhost:8000/_pdu/health"]
      interval: 30s
      timeout: 5s
      retries: 3
    deploy:
      resources:
        limits:
          cpus: '2.0'
          memory: 2048M
```

---

## 4. Kubernetes Manifests

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: pydataui-app
  labels:
    app: pydataui
spec:
  replicas: 3
  selector:
    matchLabels:
      app: pydataui
  template:
    metadata:
      labels:
        app: pydataui
    spec:
      containers:
      - name: web
        image: your-registry.com/data/pydataui-app:v0.2.0
        ports:
        - containerPort: 8000
        env:
        - name: PYDATAUI_HOST
          value: "0.0.0.0"
        - name: PYDATAUI_PORT
          value: "8000"
        - name: PYDATAUI_SESSION_SECRET
          valueFrom:
            secretKeyRef:
              name: pdu-secrets
              key: session-secret
        livenessProbe:
          httpGet:
            path: /_pdu/health
            port: 8000
          initialDelaySeconds: 5
          periodSeconds: 10
        readinessProbe:
          httpGet:
            path: /_pdu/health
            port: 8000
          initialDelaySeconds: 2
          periodSeconds: 5
        resources:
          requests:
            cpu: "250m"
            memory: "256Mi"
          limits:
            cpu: "1000m"
            memory: "1024Mi"
---
apiVersion: v1
kind: Service
metadata:
  name: pydataui-service
spec:
  type: ClusterIP
  ports:
  - port: 80
    targetPort: 8000
  selector:
    app: pydataui
```

---

## 5. Systemd Service (Linux Server)

Create `/etc/systemd/system/pydataui.service`:

```ini
[Unit]
Description=PyDataUI Production Service
After=network.target

[Service]
User=www-data
Group=www-data
WorkingDirectory=/var/www/my-pydataui-app
Environment="PATH=/var/www/my-pydataui-app/venv/bin"
Environment="PYDATAUI_HOST=127.0.0.1"
Environment="PYDATAUI_PORT=8000"
Environment="PYDATAUI_SESSION_SECRET=your-32-char-random-secret-key-here"
# Run with Granian (Rust Tokio) or Uvicorn
ExecStart=/var/www/my-pydataui-app/venv/bin/granian --interface asgi app:app.asgi_app --host 127.0.0.1 --port 8000 --workers 4
Restart=always
RestartSec=3

[Install]
WantedBy=multi-user.target
```

Enable and start:
```bash
sudo systemctl daemon-reload
sudo systemctl enable --now pydataui
```

---

## 6. Nginx Reverse Proxy Configuration

```nginx
server {
    listen 80;
    server_name analytics.company.internal;
    return 301 https://$host$request_uri;
}

server {
    listen 443 ssl http2;
    server_name analytics.company.internal;

    ssl_certificate /etc/letsencrypt/live/analytics.company.internal/fullchain.pem;
    ssl_certificate_key /etc/letsencrypt/live/analytics.company.internal/privkey.pem;

    # Static assets cache
    location /_pdu/static/ {
        proxy_pass http://127.0.0.1:8000;
        proxy_set_header Host $host;
        expires 7d;
        add_header Cache-Control "public, no-transform";
    }

    # Application & HTMX traffic
    location / {
        proxy_pass http://127.0.0.1:8000;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;

        # WebSocket / Long-lived requests
        proxy_http_version 1.1;
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection "upgrade";
        proxy_read_timeout 300s;
    }
}
```

---

## 7. Zero-Config Public Tunnels (`share=True`) via Free Cloudflare Tunnel

PyDataUI supports zero-configuration public internet sharing with **no cost and no account or API key required**. When `share=True` is passed to `app.run(...)`, PyDataUI automatically uses **Cloudflare Quick Tunnels (`*.trycloudflare.com`)** (auto-bootstrapping the official `cloudflared` binary into `~/.pydataui/bin/` if needed):

```python
from pydataui import App
from pydataui.components import Container, Heading, Text

app = App(title="Public Demo App")

@app.page("/")
def home():
    return Container(
        Heading("Live PyDataUI Public Tunnel!", level=1),
        Text("Share this HTTPS URL with stakeholders, clients, or testers anywhere."),
    )

if __name__ == "__main__":
    # Generates a free live https://<subdomain>.trycloudflare.com URL in seconds
    app.run(share=True)
```

Or launch directly from the CLI:
```bash
pydataui run app.py --share
```

### Jupyter, VS Code Notebooks & Google Colab (`share=True` Without `nest_asyncio`)
You do **not** need `nest_asyncio` or manual `threading.Thread(...)` calls in notebooks. `app.run(share=True)` automatically detects active notebook event loops, binds Uvicorn on a clean background thread before opening the Cloudflare tunnel, restarts cleanly on cell re-runs, and stops cleanly with `app.stop()`:

```python
from pydataui import App
from pydataui.components import Container, Heading, Sidebar, Text

app = App(title="AI & Sales Intelligence", theme="dark", palette="zinc")

@app.page("/")
def home():
    return Container(
        Sidebar(
            Heading("Hi, welcome to the Demo", level=3),
            Text("Built with declarative PyDataUI components."),
        ),
        Heading("Hello", level=1),
    )

app.run(share=True)           # Prints & displays live https://*.trycloudflare.com link (non-blocking)
# app.run(share=True, inline=True)  # Also embeds the app inside the notebook cell
# app.stop()                        # Stops the background server and Cloudflare tunnel
```

### Tunnel Architecture & Providers
`TunnelManager` automatically prioritizes Cloudflare Quick Tunnels and falls back seamlessly:
1. **Cloudflare Quick Tunnels (`cloudflared`)** *(Default, Free, Zero-Account)*: Uses local `cloudflared` or auto-downloads the official binary into `~/.pydataui/bin/`, exposing `https://<id>.trycloudflare.com` over IPv4 `127.0.0.1`.
2. **SSH Reverse Tunnels** (`localhost.run`, `pinggy.io`, `serveo.net`): Cross-platform fallback reverse SSH tunneling with TLS termination.
3. **Ngrok** (`pyngrok`): Optional integration when an explicit `auth_token` is supplied (`TunnelManager().create_tunnel(auth_token="...")`).

---

## 8. Automated Nginx Reverse Proxy Generator

For permanent production deployments on your own VPS or server, PyDataUI provides a built-in configuration generator that outputs an optimized Nginx reverse proxy configuration:

```python
from pydataui import generate_nginx_config

# Generate production Nginx configuration with WebSockets & SSL
nginx_config = generate_nginx_config(
    port=8000,
    domain="analytics.yourcompany.com",
    ssl=True
)

# Save to file or inspect
with open("pydataui_nginx.conf", "w") as f:
    f.write(nginx_config)
```

**Features built into the generated Nginx config:**
- **Streaming & SSE**: `proxy_buffering off;` and extended read timeouts for real-time HTMX updates and streaming AI tokens.
- **WebSocket Upgrade**: Auto-configured `Upgrade` and `Connection` headers.
- **Static Asset Caching**: 30-day client cache for `/static/` assets.
- **Security Headers**: `X-Frame-Options`, `X-Content-Type-Options`, and `X-XSS-Protection`.
- **Let's Encrypt Ready**: Native TLSv1.2 / TLSv1.3 block with automatic HTTP → HTTPS redirect.

---

## 9. Environment Variables Reference

All PyDataUI settings can be configured via environment variables prefixed with `PYDATAUI_`:

| Variable | Default | Description |
|---|---|---|
| `PYDATAUI_TITLE` | `PyDataUI App` | Application browser title |
| `PYDATAUI_HOST` | `127.0.0.1` | Network interface to bind to |
| `PYDATAUI_PORT` | `8000` | Port number |
| `PYDATAUI_DEBUG` | `false` | Enable verbose logging |
| `PYDATAUI_SESSION_SECRET` | Auto-generated | Secret key for signing session cookies |
| `PYDATAUI_SESSION_MAX_AGE`| `86400` | Session lifetime in seconds (24 hours) |
| `PYDATAUI_API_PREFIX` | `/api` | Base path for auto-generated REST APIs |
| `PYDATAUI_THEME` | `light` | Default theme: `light` or `dark` |
| `PYDATAUI_STORAGE` | Auto (`memory` or `sqlite`) | Pluggable store (`sqlite:///path/to/storage.db`) |

---

## 10. Production Security Checklist

- [ ] **Secret Key**: Set `PYDATAUI_SESSION_SECRET` to a high-entropy string (e.g. `openssl rand -hex 32`).
- [ ] **HTTPS**: Terminate SSL/TLS at your load balancer or Nginx reverse proxy.
- [ ] **API Keys**: Revoke test keys before promoting to production.
- [ ] **Multi-Worker Storage**: Set `PYDATAUI_STORAGE="sqlite:///path/to/storage.db"` or let PyDataUI auto-configure `.pydataui_storage.db` when running multi-worker (`--workers 4+`).
- [ ] **CORS**: Configure `cors_origins` in `AppConfig` to restrict cross-origin API calls.
