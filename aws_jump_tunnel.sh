#!/usr/bin/env bash
set -euo pipefail

# --- Defaults (override via env vars or inline) ---
JUMP_HOST="${JUMP_HOST:-184.73.57.198}"
TARGET_HOST="${TARGET_HOST:-172.32.45.2}"

# Common AWS AMIs:
JUMP_USER="${JUMP_USER:-ec2-user}"     # or ubuntu
TARGET_USER="${TARGET_USER:-ec2-user}" # or ubuntu

SSH_KEY="${SSH_KEY:-$HOME/.ssh/mykey.pem}"

# Modes: shell | forward | socks
MODE="${MODE:-shell}"

# For MODE=forward or MODE=socks
LOCAL_BIND="${LOCAL_BIND:-127.0.0.1}"
LOCAL_PORT="${LOCAL_PORT:-15432}"

# For MODE=forward only (remote endpoint as seen FROM the target instance)
REMOTE_HOST="${REMOTE_HOST:-127.0.0.1}"
REMOTE_PORT="${REMOTE_PORT:-5432}"

# --- SSH options ---
COMMON_OPTS=(
  -i "$SSH_KEY"
  -o IdentitiesOnly=yes
  -o ServerAliveInterval=30
  -o ServerAliveCountMax=3
  -o ExitOnForwardFailure=yes
  -o StrictHostKeyChecking=accept-new
)

JUMP_SPEC="${JUMP_USER}@${JUMP_HOST}"
TARGET_SPEC="${TARGET_USER}@${TARGET_HOST}"

if [[ ! -f "$SSH_KEY" ]]; then
  echo "ERROR: SSH key not found at: $SSH_KEY" >&2
  exit 1
fi

# Recommended for AWS PEM keys
chmod 600 "$SSH_KEY" 2>/dev/null || true

case "$MODE" in
  shell)
    echo "Connecting to ${TARGET_HOST} via jump ${JUMP_HOST}..."
    exec ssh "${COMMON_OPTS[@]}" -J "$JUMP_SPEC" "$TARGET_SPEC"
    ;;
  forward)
    echo "Creating tunnel: ${LOCAL_BIND}:${LOCAL_PORT} -> ${REMOTE_HOST}:${REMOTE_PORT} (via ${TARGET_HOST} through ${JUMP_HOST})"
    echo "Example use: connect your local app to ${LOCAL_BIND}:${LOCAL_PORT}"
    exec ssh "${COMMON_OPTS[@]}" -N \
      -L "${LOCAL_BIND}:${LOCAL_PORT}:${REMOTE_HOST}:${REMOTE_PORT}" \
      -J "$JUMP_SPEC" "$TARGET_SPEC"
    ;;
  socks)
    echo "Creating SOCKS5 proxy at: ${LOCAL_BIND}:${LOCAL_PORT} (via ${TARGET_HOST} through ${JUMP_HOST})"
    echo "Configure your browser/app to use SOCKS5 ${LOCAL_BIND}:${LOCAL_PORT}"
    exec ssh "${COMMON_OPTS[@]}" -N \
      -D "${LOCAL_BIND}:${LOCAL_PORT}" \
      -J "$JUMP_SPEC" "$TARGET_SPEC"
    ;;
  *)
    echo "ERROR: Unknown MODE='$MODE' (use shell|forward|socks)" >&2
    exit 1
    ;;
esac