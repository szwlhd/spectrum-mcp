# syntax=docker/dockerfile:1
FROM python:3.13-slim

# Install build dependencies (none needed for this pure-Python package)
WORKDIR /app

# Copy only what's needed for install — keeps cache layer stable
COPY pyproject.toml README.md ./
COPY connector/ ./connector/

# Install the package with HTTP transport extras (uvicorn etc.)
RUN pip install --no-cache-dir ".[http]"

# Create a non-root user and hand over ownership
RUN useradd -m spectrum && chown -R spectrum /app
USER spectrum

# Expose the default HTTP port
EXPOSE 8000

# Default environment — can all be overridden at runtime
ENV MCP_TRANSPORT=http \
    MCP_HTTP_HOST=0.0.0.0 \
    MCP_HTTP_PORT=8000

# Entrypoint — same as `python -m connector`
CMD ["python", "-m", "connector"]

