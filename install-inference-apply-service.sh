#!/usr/bin/env bash
# Install a narrowly scoped systemd socket that can run only the inference apply helper.
set -Eeuo pipefail
ROOT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
[[ -f "$ROOT_DIR/docker-apply-inference.sh" && -f "$ROOT_DIR/host_inference_apply.py" ]] || { echo "Run this from the repository checkout." >&2; exit 1; }
[[ -f "$ROOT_DIR/.env" ]] || { echo "Create .env from .env.example first." >&2; exit 1; }
command -v systemctl >/dev/null 2>&1 || { echo "systemd is required." >&2; exit 1; }
command -v groupadd >/dev/null 2>&1 || { echo "groupadd is required." >&2; exit 1; }
if [[ "$EUID" -ne 0 ]]; then exec sudo -E "$0" "$@"; fi

GROUP=localcast-inference-apply
getent group "$GROUP" >/dev/null || groupadd --system "$GROUP"
GROUP_ID="$(getent group "$GROUP" | cut -d: -f3)"
mkdir -p "$ROOT_DIR/runtime"
chmod 0755 "$ROOT_DIR/runtime"
touch "$ROOT_DIR/.env"
if grep -q '^INFERENCE_APPLY_GID=' "$ROOT_DIR/.env"; then
  sed -i "s/^INFERENCE_APPLY_GID=.*/INFERENCE_APPLY_GID=$GROUP_ID/" "$ROOT_DIR/.env"
else
  printf '\nINFERENCE_APPLY_GID=%s\n' "$GROUP_ID" >> "$ROOT_DIR/.env"
fi

cat > /etc/systemd/system/localcast-inference-apply.socket <<EOF
[Unit]
Description=LocalCast AI restricted inference apply socket

[Socket]
ListenStream=$ROOT_DIR/runtime/inference-apply.sock
SocketUser=root
SocketGroup=$GROUP
SocketMode=0660
Accept=yes
Service=localcast-inference-apply@.service
RemoveOnStop=true

[Install]
WantedBy=sockets.target
EOF

cat > /etc/systemd/system/localcast-inference-apply@.service <<EOF
[Unit]
Description=LocalCast AI llama.cpp inference apply request

[Service]
Type=exec
User=root
WorkingDirectory=$ROOT_DIR
ExecStart=/usr/bin/python3 $ROOT_DIR/host_inference_apply.py
StandardInput=socket
StandardOutput=socket
StandardError=journal
TimeoutStartSec=15min
EOF

systemctl daemon-reload
systemctl enable --now localcast-inference-apply.socket
echo "Installed restricted inference apply socket."
echo "Socket: $ROOT_DIR/runtime/inference-apply.sock"
echo "Dedicated group GID: $GROUP_ID (added to .env)."
echo "Now recreate the backend so its supplementary group and socket mount take effect."
