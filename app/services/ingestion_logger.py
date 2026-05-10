from datetime import datetime
from pathlib import Path
import re
import traceback


def safe_filename(filename: str) -> str:
    value = re.sub(r"[^A-Za-z0-9_.-]+", "-", filename).strip("-")
    return value[:120] or "document"


class IngestionLog:
    def __init__(self, filename: str):
        timestamp = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
        log_dir = Path("logs") / "ingestion"
        log_dir.mkdir(parents=True, exist_ok=True)
        self.path = log_dir / f"{timestamp}_{safe_filename(filename)}.log"
        self.filename = filename
        self.write("ingestion_log_created", filename=filename, created_at=timestamp)

    def write(self, event: str, **fields) -> None:
        timestamp = datetime.now().isoformat(timespec="seconds")
        parts = [f"[{timestamp}]", event]
        parts.extend(f"{key}={value}" for key, value in fields.items())
        with self.path.open("a", encoding="utf-8") as file:
            file.write(" | ".join(parts) + "\n")

    def exception(self, event: str, exc: Exception) -> None:
        self.write(event, error=str(exc))
        with self.path.open("a", encoding="utf-8") as file:
            file.write(traceback.format_exc() + "\n")
