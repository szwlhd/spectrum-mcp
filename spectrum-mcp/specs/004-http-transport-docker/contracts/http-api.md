# HTTP API Contracts

**Feature**: `004-http-transport-docker`
**Transport**: SSE (Server-Sent Events) over HTTP
**Base URL**: `http://<MCP_HTTP_HOST>:<MCP_HTTP_PORT>`

---

## Authentication

When `MCP_API_KEY` is set, every request **except** `GET /health` must include:

```
Authorization: Bearer <MCP_API_KEY>
```

**Rejection response** (missing or wrong key):
```http
HTTP/1.1 401 Unauthorized
Content-Type: application/json

{"error": "Unauthorized"}
```

Response time: < 100 ms (before any tool logic executes).

---

## Endpoints

### GET /health

Liveness probe. Not protected by API key.

**Request**:
```
GET /health HTTP/1.1
```

**Response** (success):
```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "status": "ok",
  "transport": "sse"
}
```

**Guarantees**:
- Always returns 200 while the process is alive.
- Response within 500 ms under normal conditions.
- Does **not** check Spectrum backend connectivity (liveness, not readiness).

---

### GET /sse

Opens the Server-Sent Events stream for MCP protocol communication.

**Request**:
```
GET /sse HTTP/1.1
Accept: text/event-stream
Authorization: Bearer <key>           (if MCP_API_KEY is set)
```

**Response**:
```http
HTTP/1.1 200 OK
Content-Type: text/event-stream
Cache-Control: no-cache

data: {"jsonrpc":"2.0","method":"...","params":{...}}

```

This is the primary channel over which the MCP server pushes responses to the client.

---

### POST /messages

Posts a JSON-RPC message to the MCP server (client → server direction).

**Request**:
```http
POST /messages HTTP/1.1
Content-Type: application/json
Authorization: Bearer <key>           (if MCP_API_KEY is set)

{"jsonrpc":"2.0","id":1,"method":"tools/call","params":{"name":"spectrum_actions_search","arguments":{"query":"address validation"}}}
```

**Response**:
```http
HTTP/1.1 202 Accepted
```

The actual tool response arrives as an SSE event on the open `/sse` stream.

---

## MCP Tool Contracts (transport-agnostic)

The three tool contracts are **unchanged** from the stdio implementation.
They are documented in `specs/001-spectrum-mcp-connector/contracts/tools.md`.

| Tool | Action |
|------|--------|
| `spectrum_actions_search` | Search the catalog by keyword/query |
| `spectrum_actions_describe` | Retrieve full schema for an action |
| `spectrum_actions_execute` | Execute an action against Spectrum |

---

## Error Responses

| Scenario | HTTP Status | Body |
|----------|-------------|------|
| Missing / wrong API key | 401 | `{"error": "Unauthorized"}` |
| Port already in use (startup) | — | Process exits with clear error message |
| Invalid `MCP_TRANSPORT` value | — | Process exits with clear error message |

---

## Sequence Diagram

```
MCP Client                connector (HTTP mode)          Spectrum
    │                           │                            │
    │── GET /sse ───────────────►│                            │
    │◄── 200 SSE stream ────────│                            │
    │                           │                            │
    │── POST /messages ─────────►│                            │
    │   tools/call               │── REST/SOAP ──────────────►│
    │                           │◄── response ───────────────│
    │◄── SSE event: result ─────│                            │
```

