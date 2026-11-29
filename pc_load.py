"""Opt-in local PC load sampler. No network, prompts, chats, or file contents.
CPU/RAM/process information comes from psutil (BSD-3-Clause). NVIDIA GPU 0
telemetry is read from a locally installed nvidia-smi when available.
"""
from __future__ import annotations

import csv
import json
import os
import shutil
import subprocess
import sys
import tempfile
from collections import deque
from datetime import datetime, timezone
from pathlib import Path
from threading import Event, Thread

try:
    import psutil
except ImportError:
    psutil = None

AI_PROCESSES = frozenset({
    "ollama.exe", "ollama", "lm studio.exe", "lmstudio.exe", "lm studio",
    "llama-server.exe", "llama-cli.exe", "llama-server", "llama-cli",
})
MAX_HISTORY = 900


def gpu_snapshot(*, which=shutil.which, runner=subprocess.run) -> dict:
    """Read NVIDIA GPU 0 only; unavailable measurements remain None, never zero."""
    empty = {"gpu_status": "UNAVAILABLE", "gpu_percent": None,
             "vram_used_mib": None, "vram_total_mib": None,
             "gpu_temp_c": None}
    executable = which("nvidia-smi")
    if not executable:
        return empty
    command = [
        executable,
        "--query-gpu=utilization.gpu,memory.used,memory.total,temperature.gpu",
        "--format=csv,noheader,nounits",
    ]
    try:
        options = {"capture_output": True, "text": True, "timeout": 3, "check": False}
        if sys.platform == "win32":
            # nvidia-smi is a console executable. Keep its polling windowless
            # so monitoring cannot steal focus from the user's active app.
            options["creationflags"] = subprocess.CREATE_NO_WINDOW
        completed = runner(command, **options)
        if completed.returncode != 0 or not completed.stdout.strip():
            return empty
        fields = next(csv.reader(completed.stdout.splitlines()))
        if len(fields) != 4:
            return empty

        def number(value):
            try:
                return float(value.strip())
            except (TypeError, ValueError):
                return None

        usage, used, total, temperature = (number(field) for field in fields)
        if usage is None:
            return empty
        return {"gpu_status": "MEASURED_NVIDIA_GPU_0", "gpu_percent": usage,
                "vram_used_mib": used, "vram_total_mib": total,
                "gpu_temp_c": temperature}
    except (OSError, ValueError, subprocess.TimeoutExpired):
        return empty


def sample(path: str | Path, gpu_reader=gpu_snapshot) -> dict:
    """Single on-demand snapshot. Process names are indicators, not proof of AI usage."""
    if psutil is None:
        raise RuntimeError("PC load optional dependency psutil is unavailable")
    cpu = float(psutil.cpu_percent(interval=0.1))
    mem = psutil.virtual_memory()
    disk = psutil.disk_usage(str(path))
    rows = []
    detected = []
    for proc in psutil.process_iter(["pid", "name", "memory_info", "create_time"]):
        try:
            info = proc.info
            name = str(info.get("name") or "")
            if not name:
                continue
            cpu_process = None  # Fresh process objects have no calibrated CPU baseline
            rss = info.get("memory_info")
            row = {"pid": int(info["pid"]), "name": name,
                   "create_time": float(info["create_time"]),
                   "cpu_percent": cpu_process,
                   "memory_bytes": int(rss.rss) if rss is not None else None}
            rows.append(row)
            if name.casefold() in AI_PROCESSES:
                detected.append({"pid": row["pid"], "name": name})
        except (psutil.NoSuchProcess, psutil.AccessDenied, psutil.ZombieProcess,
                PermissionError, OSError):
            continue
    rows.sort(key=lambda p: p["memory_bytes"] or 0, reverse=True)
    result = {
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "cpu_percent": cpu, "ram_percent": float(mem.percent),
        "ram_used_bytes": int(mem.used), "ram_total_bytes": int(mem.total),
        "disk_percent": float(disk.percent),
        "top_processes": rows[:8],
        "observed_processes": [{"name": p["name"],
                                "memory_mib": round((p["memory_bytes"] or 0) / 1048576, 1)}
                               for p in rows],
        "local_ai_related_process_candidates": detected,
        "local_ai_detection": "PROCESS_NAME_CANDIDATES" if detected else "NOT_OBSERVED",
        "cpu_temp_c": None, "temperature_status": "UNAVAILABLE",
        "limitations": (
            "Process name candidates do not prove active AI inference. "
            "Cloud AI browser usage cannot be inferred from resource load. "
            "Unsupported GPU sensors and CPU temperature remain unavailable."
        ),
    }
    result.update(gpu_reader())
    return result


def history_path() -> Path:
    """Local only: no history is collected until monitoring is explicitly started."""
    root = Path(os.environ.get("LOCALAPPDATA") or Path.home() / "AppData" / "Local")
    return root / "AIPCPerformanceMonitor" / "pc_load_history.json"


def save_history(data: list[dict], *, destination: Path | None = None) -> Path:
    """Atomically save limited resource-only snapshots, no file or chat content."""
    target = destination or history_path()
    if target.exists() and target.is_symlink():
        raise ValueError("Refusing to overwrite a symlink")
    target.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix=".pc-load-", suffix=".tmp", dir=target.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            allowed = ("timestamp_utc", "cpu_percent", "ram_percent",
                       "ram_used_bytes", "ram_total_bytes", "disk_percent",
                       "gpu_percent", "gpu_status", "cpu_temp_c")
            safe = [{key: sample.get(key) for key in allowed if key in sample}
                    for sample in data[-MAX_HISTORY:]]
            json.dump({"schema": 1, "samples": safe}, f,
                      ensure_ascii=False, indent=2)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, target)
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)
    return target


def delete_history(*, destination: Path | None = None) -> bool:
    target = destination or history_path()
    if target.is_symlink():
        raise ValueError("Refusing to follow history symlink")
    if target.exists():
        target.unlink()
        return True
    return False


class LocalMonitor:
    """Starts OFF, samples every 2 seconds when explicitly enabled."""
    def __init__(self, disk: str | Path, interval: float = 2):
        if not 1 <= interval <= 30:
            raise ValueError("Interval must be 1-30 seconds")
        self.disk = Path(disk)
        self.interval = interval
        self.stop_event = Event()
        self.worker: Thread | None = None
        self.history: deque[dict] = deque(maxlen=MAX_HISTORY)
        self.errors: deque[str] = deque(maxlen=12)
        self.on_sample = None

    def start(self):
        if self.worker and self.worker.is_alive():
            return
        self.stop_event.clear()
        def run():
            while not self.stop_event.is_set():
                try:
                    result = sample(self.disk)
                    # Process names/PIDs are needed for current alerts, not history.
                    # Never retain all process details in the 30-minute buffer.
                    self.history.append({key: value for key, value in result.items()
                                         if key not in ("observed_processes", "top_processes",
                                                        "local_ai_related_process_candidates")})
                    if self.on_sample is not None:
                        self.on_sample(result)
                except (OSError, ValueError, RuntimeError) as exc:
                    self.errors.append(type(exc).__name__ + ": " + str(exc))
                if self.stop_event.wait(self.interval):
                    break
        self.worker = Thread(target=run, daemon=True, name="ai-pc-local-sampler")
        self.worker.start()

    def stop(self):
        self.stop_event.set()
        if self.worker and self.worker.is_alive():
            self.worker.join(timeout=3)
