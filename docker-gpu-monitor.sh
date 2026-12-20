#!/usr/bin/env bash
set -Eeuo pipefail

INTERVAL_SECONDS="${GPU_TELEMETRY_INTERVAL_SECONDS:-2}"
case "$INTERVAL_SECONDS" in
  0.25|0.5|1|2|3|4|5|10|15|20|30) ;;
  *) INTERVAL_SECONDS=3 ;;
esac
mkdir -p /host-runtime

while true; do
  gpu_query_ok=0
  if command -v nvidia-smi >/dev/null 2>&1; then
    if timeout --signal=TERM --kill-after=2s 5s nvidia-smi --query-gpu=uuid,name,utilization.gpu,memory.used,memory.total,temperature.gpu,power.draw,power.limit --format=csv,noheader,nounits 2>/dev/null |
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
      gpu_query_ok=1
    else
      python3 -c 'import datetime,json,os,tempfile
payload={"schema_version":1,"status":"unavailable","captured_at":datetime.datetime.now(datetime.timezone.utc).isoformat(),"gpus":[],"error":"GPU telemetry query failed"}
fd,tmp=tempfile.mkstemp(prefix=".gpu-telemetry-",suffix=".tmp",dir="/host-runtime")
with os.fdopen(fd,"w",encoding="utf-8") as f: json.dump(payload,f);f.write("\n")
os.chmod(tmp,0o644);os.replace(tmp,"/host-runtime/gpu-telemetry.json")' || true
    fi
  else
    python3 -c 'import datetime,json,os,tempfile
payload={"schema_version":1,"status":"unavailable","captured_at":datetime.datetime.now(datetime.timezone.utc).isoformat(),"gpus":[],"error":"nvidia-smi unavailable"}
fd,tmp=tempfile.mkstemp(prefix=".gpu-telemetry-",suffix=".tmp",dir="/host-runtime")
with os.fdopen(fd,"w",encoding="utf-8") as f: json.dump(payload,f);f.write("\n")
os.chmod(tmp,0o644);os.replace(tmp,"/host-runtime/gpu-telemetry.json")' || true
  fi
  GPU_QUERY_OK="$gpu_query_ok" python3 - <<'PY' || true
import datetime, json, os, tempfile, time
state_path = "/tmp/system-telemetry-state.json"
try:
    with open(state_path, encoding="utf-8") as handle:
        state = json.load(handle)
    if not isinstance(state, dict): state = {}
except (OSError, ValueError, TypeError):
    state = {}
now = time.time()
system = {"source": "host /proc", "metrics": {}}

# CPU and memory are collected independently so one broken /proc read cannot
# suppress both dashboard metrics.
try:
    with open("/host-proc/stat", encoding="ascii") as handle:
        fields = handle.readline().split()
    if not fields or fields[0] != "cpu" or len(fields) < 5:
        raise ValueError("Host CPU counters unavailable")
    counters = [int(value) for value in fields[1:]]
    # guest and guest_nice are already included in user and nice; counting
    # them again inflates the denominator and understates CPU utilisation.
    total = sum(counters[:8])
    idle = counters[3] + (counters[4] if len(counters) > 4 else 0)
    previous_total, previous_idle = state.get("cpu_total"), state.get("cpu_idle")
    state["cpu_total"], state["cpu_idle"] = total, idle
    if isinstance(previous_total, int) and isinstance(previous_idle, int):
        delta_total, delta_idle = total - previous_total, idle - previous_idle
        if delta_total > 0 and 0 <= delta_idle <= delta_total:
            value = round(max(0.0, min(100.0, 100.0 * (delta_total - delta_idle) / delta_total)), 1)
            system["cpu_utilization_pct"] = value
            state["last_cpu_pct"], state["last_cpu_at"] = value, now
            system["metrics"]["cpu"] = {"status": "live", "captured_at": datetime.datetime.fromtimestamp(now, datetime.timezone.utc).isoformat()}
        else:
            raise ValueError("Host CPU counters did not advance")
    else:
        system["cpu_utilization_pct"] = None
        system["metrics"]["cpu"] = {"status": "warming_up", "age_seconds": None}
except (OSError, ValueError, TypeError, IndexError, OverflowError):
    last, last_at = state.get("last_cpu_pct"), state.get("last_cpu_at")
    if isinstance(last, (int, float)) and isinstance(last_at, (int, float)):
        system["cpu_utilization_pct"] = last
        system["metrics"]["cpu"] = {"status": "stale", "age_seconds": round(max(0, now-last_at), 1),
                                    "captured_at": datetime.datetime.fromtimestamp(last_at, datetime.timezone.utc).isoformat()}
    else:
        system["cpu_utilization_pct"] = None
        system["metrics"]["cpu"] = {"status": "unavailable", "age_seconds": None}

try:
    memory = {}
    with open("/host-proc/meminfo", encoding="ascii") as handle:
        for line in handle:
            key, separator, raw = line.partition(":")
            if separator and key in {"MemTotal", "MemAvailable"}:
                memory[key] = int(raw.strip().split()[0])
    total_kib, available_kib = memory["MemTotal"], memory["MemAvailable"]
    if total_kib <= 0 or available_kib < 0:
        raise ValueError("Host memory counters invalid")
    used_mb, total_mb = max(0.0, (total_kib-available_kib)/1024.0), total_kib/1024.0
    values = {"memory_used_mb": round(used_mb, 1), "memory_total_mb": round(total_mb, 1),
              "memory_utilization_pct": round(min(100.0, 100.0*used_mb/total_mb), 1)}
    system.update(values)
    state["last_memory"] = {**values, "captured_at": now}
    system["metrics"]["memory"] = {"status": "live", "captured_at": datetime.datetime.fromtimestamp(now, datetime.timezone.utc).isoformat()}
except (OSError, ValueError, TypeError, KeyError, IndexError, OverflowError):
    previous = state.get("last_memory")
    if isinstance(previous, dict) and isinstance(previous.get("captured_at"), (int, float)):
        system.update({key: previous.get(key) for key in ("memory_used_mb", "memory_total_mb", "memory_utilization_pct")})
        system["metrics"]["memory"] = {"status": "stale", "age_seconds": round(max(0, now-previous["captured_at"]), 1),
                                       "captured_at": datetime.datetime.fromtimestamp(previous["captured_at"], datetime.timezone.utc).isoformat()}
    else:
        system.update({"memory_used_mb": None, "memory_total_mb": None, "memory_utilization_pct": None})
        system["metrics"]["memory"] = {"status": "unavailable", "age_seconds": None}

try:
    fd, tmp_state = tempfile.mkstemp(prefix=".system-state-", dir="/tmp")
    with os.fdopen(fd, "w", encoding="utf-8") as handle:
        json.dump(state, handle, separators=(",", ":"))
    os.replace(tmp_state, state_path)
except OSError:
    pass

path = "/host-runtime/gpu-telemetry.json"
try:
    with open(path, encoding="utf-8") as handle:
        payload = json.load(handle)
    if not isinstance(payload, dict): payload = {"schema_version": 1, "status": "unavailable", "gpus": []}
except (OSError, ValueError, TypeError):
    payload = {"schema_version": 1, "status": "unavailable", "gpus": []}
# The collector refreshes the envelope timestamp. Never let that make GPU
# samples from a failed/missing query appear fresh merely because CPU/DRAM ran.
if os.environ.get("GPU_QUERY_OK") != "1":
    payload["status"] = "unavailable"
    payload["gpus"] = []
    payload["error"] = "GPU telemetry query failed or nvidia-smi is unavailable"
payload["system"] = system
payload["captured_at"] = datetime.datetime.now(datetime.timezone.utc).isoformat()
fd, tmp = tempfile.mkstemp(prefix=".system-telemetry-", suffix=".tmp", dir="/host-runtime")
try:
    with os.fdopen(fd, "w", encoding="utf-8") as handle:
        json.dump(payload, handle, separators=(",", ":"))
        handle.write(chr(10))
    os.chmod(tmp, 0o644)
    os.replace(tmp, path)
finally:
    if os.path.exists(tmp): os.unlink(tmp)
PY
  sleep "$INTERVAL_SECONDS"
done
