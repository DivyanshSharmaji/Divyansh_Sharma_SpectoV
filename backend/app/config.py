from __future__ import annotations
import os
from pathlib import Path
from dotenv import load_dotenv

load_dotenv()

BASE_DIR = Path(__file__).resolve().parents[1]
DATA_DIR = Path(os.getenv("DATA_DIR", BASE_DIR / "data"))
DATA_DIR.mkdir(parents=True, exist_ok=True)

class Settings:
    app_name: str = os.getenv("APP_NAME", "NeuroRoute")
    app_env: str = os.getenv("APP_ENV", "development")
    database_path: str = os.getenv("DATABASE_PATH", str(DATA_DIR / "neuro_route.db"))
    upload_dir: str = os.getenv("UPLOAD_DIR", str(DATA_DIR / "uploads"))
    ollama_base_url: str = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434").rstrip("/")
    small_model: str = os.getenv("OLLAMA_SMALL_MODEL", "qwen2.5:3b")
    large_model: str = os.getenv("OLLAMA_LARGE_MODEL", "qwen2.5:7b")
    vision_model: str = os.getenv("OLLAMA_VISION_MODEL", "qwen2.5vl:3b")
    ollama_timeout: float = float(os.getenv("OLLAMA_TIMEOUT_SECONDS", "90"))
    enable_ollama: bool = os.getenv("ENABLE_OLLAMA", "true").lower() == "true"
    confidence_threshold: float = float(os.getenv("CONFIDENCE_THRESHOLD", "0.72"))
    max_execution_steps: int = int(os.getenv("MAX_EXECUTION_STEPS", "8"))
    max_upload_mb: int = int(os.getenv("MAX_UPLOAD_MB", "15"))
    tenant_id: str = os.getenv("DEMO_TENANT_ID", "demo-store")
    customer_id: str = os.getenv("DEMO_CUSTOMER_ID", "cust_001")

settings = Settings()
Path(settings.upload_dir).mkdir(parents=True, exist_ok=True)
