import json
from datetime import datetime, timezone
from typing import Any, Dict

def _iso_to_millis(iso_str: str) -> int:
    s = iso_str.strip()
    if s.endswith("Z"):
        s = s[:-1] + "+00:00"
    dt = datetime.fromisoformat(s)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    else:
        dt = dt.astimezone(timezone.utc)
    return int(dt.timestamp() * 1000)

def convert_timestamp_to_millis(record: Dict[str, Any]) -> int:
    ms_candidates = ("timestamp", "time_ms", "ts", "epochMillis", "millis")
    for key in ms_candidates:
        if key in record and isinstance(record[key], (int, float, str)):
            try:
                val = int(float(record[key]))
                if val < 10_000_000_000:
                    return val * 1000
                return val
            except (ValueError, TypeError):
                pass
    iso_candidates = ("time", "timestamp_iso", "isoTime", "createdAt", "datetime", "dateTime", "eventTime")
    for key in iso_candidates:
        if key in record and isinstance(record[key], str):
            return _iso_to_millis(record[key])
    nested_paths = [
        ("meta", "time"), ("meta", "timestamp"),
        ("header", "time"), ("header", "timestamp"),
        ("data", "time"), ("data", "timestamp"),
    ]
    for p in nested_paths:
        ref = record
        ok = True
        for k in p:
            if isinstance(ref, dict) and k in ref:
                ref = ref[k]
            else:
                ok = False
                break
        if ok and isinstance(ref, str):
            return _iso_to_millis(ref)
    raise ValueError("No recognizable timestamp field found.")

def unify_record(record: Dict[str, Any]) -> Dict[str, Any]:
    ts_ms = convert_timestamp_to_millis(record)
    scalar_aliases = {
        "deviceId": ("deviceId", "device_id", "device", "sensor", "machineId", "machine_id"),
        "site": ("site", "location", "plant", "factory"),
        "message": ("message", "msg", "statusText", "status"),
        "level": ("level", "severity"),
    }
    metric_keys_common = (
        "temperature", "temp", "pressure", "press", "rpm", "speed",
        "vibration", "vibe", "current", "amps", "voltage", "volts",
        "power", "kw", "kW", "humidity", "hum", "throughput", "rate",
    )
    unified: Dict[str, Any] = {"timestamp": ts_ms}
    for target_key, aliases in scalar_aliases.items():
        for a in aliases:
            if a in record:
                unified[target_key] = record[a]
                break
        if target_key not in unified:
            for nest_key in ("meta", "header", "info"):
                if nest_key in record and isinstance(record[nest_key], dict):
                    for a in aliases:
                        if a in record[nest_key]:
                            unified[target_key] = record[nest_key][a]
                            break
                if target_key in unified:
                    break
    metrics: Dict[str, Any] = {}
    for m_container_key in ("metrics", "readings", "data", "payload"):
        if m_container_key in record and isinstance(record[m_container_key], dict):
            for k, v in record[m_container_key].items():
                norm_k = {
                    "temp": "temperature", "press": "pressure", "volts": "voltage",
                    "amps": "current", "hum": "humidity", "kW": "power",
                    "kw": "power", "vibe": "vibration", "speed": "rpm",
                }.get(k, k)
                metrics[norm_k] = v
            break
    for k in record.keys():
        if k in metric_keys_common:
            norm_k = {
                "temp": "temperature", "press": "pressure", "volts": "voltage",
                "amps": "current", "hum": "humidity", "kW": "power",
                "kw": "power", "vibe": "vibration", "speed": "rpm",
            }.get(k, k)
            metrics[norm_k] = record[k]
    if metrics:
        unified["metrics"] = metrics
    return unified

if __name__ == "__main__":
    try:
        with open("data-1.json", "r", encoding="utf-8") as f1, open("data-2.json", "r", encoding="utf-8") as f2:
            d1 = json.load(f1)
            d2 = json.load(f2)
        print("Unified 1:", json.dumps(unify_record(d1), indent=2))
        print("Unified 2:", json.dumps(unify_record(d2), indent=2))
    except FileNotFoundError:
        pass
