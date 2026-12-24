#!/usr/bin/env bash
set -Eeuo pipefail
ROOT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
cd "$ROOT_DIR"
mkdir -p runtime
tmp="runtime/.gpu-inventory.$$.tmp"
trap 'rm -f "$tmp"' EXIT
if ! command -v nvidia-smi >/dev/null 2>&1; then
  printf '{"schema_version":1,"gpus":[],"error":"nvidia-smi unavailable"}\n' > "$tmp"
else
  nvidia-smi --query-gpu=uuid,name,memory.total,memory.free --format=csv,noheader,nounits |
  python3 -c 'import csv,json,sys,datetime
rows=[]
for row in csv.reader(sys.stdin):
 if len(row)!=4: continue
 uuid,name,total,free=[x.strip() for x in row]
 try: total,free=int(total),int(free)
 except ValueError: continue
 if uuid.startswith("GPU-"): rows.append({"uuid":uuid,"name":name,"memory_total_mb":total,"memory_free_mb":free})
print(json.dumps({"schema_version":1,"detected_at":datetime.datetime.now(datetime.timezone.utc).isoformat(),"gpus":rows},indent=2))' > "$tmp"
fi
chmod 0644 "$tmp"
mv "$tmp" runtime/gpu-inventory.json
trap - EXIT
echo "GPU inventory refreshed (metadata only; no host GPU assignments were changed)."
