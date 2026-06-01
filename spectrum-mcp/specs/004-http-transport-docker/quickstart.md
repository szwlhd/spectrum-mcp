# Quickstart: HTTP Mode & Docker

**Feature**: `004-http-transport-docker`

---

## Prerequisites

- Python 3.11+ (project uses 3.13)
- Spectrum server running at `http://127.0.0.1:18080`
- For Docker: Docker Engine 24+

---

## Option A — Run HTTP mode locally (no Docker)

```bash
# 1. Install with HTTP extras
cd /path/to/spectrum-mcp
pip install -e ".[http]"

# 2. Start in HTTP mode
MCP_TRANSPORT=http \
MCP_HTTP_PORT=8000 \
MCP_API_KEY=mysecret \
SPECTRUM_BASE_URL=http://127.0.0.1:18080 \
SPECTRUM_USERNAME=admin \
SPECTRUM_PASSWORD=admin \
python -m connector
```

Test it:
```bash
# Health check
curl http://localhost:8000/health

# Tool call — search (requires an MCP SSE client)
# Use any MCP client that supports SSE transport pointed at http://localhost:8000
```

---

## Option B — Build and run the Docker image

```bash
# 1. Build
docker build -t spectrum-mcp:latest .

# 2. Run
docker run --rm \
  --network host \
  -e MCP_TRANSPORT=http \
  -e MCP_HTTP_PORT=8000 \
  -e MCP_API_KEY=mysecret \
  -e SPECTRUM_BASE_URL=http://127.0.0.1:18080 \
  -e SPECTRUM_USERNAME=admin \
  -e SPECTRUM_PASSWORD=admin \
  spectrum-mcp:latest
```

---

## Option C — Docker Compose (connector + nginx proxy together)

```bash
docker compose up -d
```

The `docker-compose.yml` declares both `dcg-proxy` (nginx) and `spectrum-mcp` services.
Set secrets via a `.env` file (never committed):

```bash
# .env (gitignored)
SPECTRUM_USERNAME=admin
SPECTRUM_PASSWORD=admin
MCP_API_KEY=mysecret
```

---

## Connecting an MCP client (JetBrains Copilot)

To point JetBrains Copilot at the hosted HTTP connector instead of the local stdio process,
update `~/.config/github-copilot/intellij/mcp.json`:

```json
{
  "servers": {
    "spectrum-mcp": {
      "type": "sse",
      "url": "http://localhost:8000/sse",
      "headers": {
        "Authorization": "Bearer mysecret"
      }
    }
  }
}
```

---

## Switching back to stdio mode

Remove `MCP_TRANSPORT` (or set it to `stdio`). The server behaves exactly as before.

```bash
# stdio mode (default — no change from pre-feature behaviour)
SPECTRUM_BASE_URL=http://127.0.0.1:18080 \
SPECTRUM_USERNAME=admin \
SPECTRUM_PASSWORD=admin \
python -m connector
```

---

## Environment Variable Reference

| Variable | Default | Description |
|----------|---------|-------------|
| `MCP_TRANSPORT` | `stdio` | `stdio` or `http` |
| `MCP_HTTP_HOST` | `0.0.0.0` | Bind host (HTTP mode only) |
| `MCP_HTTP_PORT` | `8000` | Bind port (HTTP mode only) |
| `MCP_API_KEY` | _(none)_ | Bearer key; absent = unauthenticated (warning logged) |
| `SPECTRUM_BASE_URL` | `http://localhost:18080` | Spectrum server URL |
| `SPECTRUM_USERNAME` | _(none)_ | Spectrum username |
| `SPECTRUM_PASSWORD` | _(none)_ | Spectrum password |
| `SPECTRUM_TOKEN_TTL` | `60` | Session token TTL in minutes |

