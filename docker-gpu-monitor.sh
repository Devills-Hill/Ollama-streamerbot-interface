#!/usr/bin/env bash
set -Eeuo pipefail

INTERVAL_SECONDS="${GPU_TELEMETRY_INTERVAL_SECONDS:-3}"
if [[ ! "$INTERVAL_SECONDS" =~ ^[0-9]+$ ]] || (( INTERVAL_SECONDS < 1 || INTERVAL_SECONDS > 30 )); then
  INTERVAL_SECONDS=3
fi
mkdir -p /host-runtime

while true; do
  if command -v nvidia-smi >/dev/null 2>&1; then
    if nvidia-smi --query-gpu=uuid,name,utilization.gpu,memory.used,memory.total,temperature.gpu,power.draw,power.limit --format=csv,noheader,nounits 2>/dev/null |
      python3 -c 'import csv,datetime,json,math,os,sys,tempfile
rows=[]
def number(value):
 value=value.strip()
 if not value or value.upper() in {"N/A","NA","[NOT SUPPORTED]"}: return None
 try:
  result=float(value)
  return result if math.isfinite(result) and result >= 0 else None
 except ValueError: return None
for row in csv.reader(sys.stdin):
 if len(row)!=8: continue
 uuid,name,util,used,total,temp,power,limit=[item.strip() for item in row]
 if not uuid.startswith("GPU-"): continue
 rows.append({"uuid":uuid,"name":name[:120],"utilization_gpu_pct":number(util),
  "memory_used_mb":number(used),"memory_total_mb":number(total),
  "temperature_c":number(temp),"power_draw_w":number(power),"power_limit_w":number(limit)})
payload={"schema_version":1,"status":"live","captured_at":datetime.datetime.now(datetime.timezone.utc).isoformat(),"gpus":rows}
path="/host-runtime/gpu-telemetry.json"
fd,tmp=tempfile.mkstemp(prefix=".gpu-telemetry-",suffix=".tmp",dir="/host-runtime")
try:
 with os.fdopen(fd,"w",encoding="utf-8") as handle:
  json.dump(payload,handle,separators=(",",":"));handle.write("\n");handle.flush();os.fsync(handle.fileno())
 os.chmod(tmp,0o644);os.replace(tmp,path)
finally:
 if os.path.exists(tmp): os.unlink(tmp)' ; then
      :
    else
      python3 -c 'import datetime,json,os,tempfile
payload={"schema_version":1,"status":"unavailable","captured_at":datetime.datetime.now(datetime.timezone.utc).isoformat(),"gpus":[],"error":"GPU telemetry query failed"}
fd,tmp=tempfile.mkstemp(prefix=".gpu-telemetry-",suffix=".tmp",dir="/host-runtime")
with os.fdopen(fd,"w",encoding="utf-8") as f: json.dump(payload,f);f.write("\n")
os.chmod(tmp,0o644);os.replace(tmp,"/host-runtime/gpu-telemetry.json")'
    fi
  else
    python3 -c 'import datetime,json,os,tempfile
payload={"schema_version":1,"status":"unavailable","captured_at":datetime.datetime.now(datetime.timezone.utc).isoformat(),"gpus":[],"error":"nvidia-smi unavailable"}
fd,tmp=tempfile.mkstemp(prefix=".gpu-telemetry-",suffix=".tmp",dir="/host-runtime")
with os.fdopen(fd,"w",encoding="utf-8") as f: json.dump(payload,f);f.write("\n")
os.chmod(tmp,0o644);os.replace(tmp,"/host-runtime/gpu-telemetry.json")'
  fi
  sleep "$INTERVAL_SECONDS"
done
