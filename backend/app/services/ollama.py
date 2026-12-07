from __future__ import annotations
import base64, json, time
from pathlib import Path
import httpx
from ..config import settings

class ModelResult:
    def __init__(self, text: str, model: str, prompt_tokens: int=0, output_tokens: int=0,
                 latency_ms: float=0.0, available: bool=True, error: str|None=None):
        self.text=text; self.model=model; self.prompt_tokens=prompt_tokens
        self.output_tokens=output_tokens; self.latency_ms=latency_ms
        self.available=available; self.error=error

    @property
    def total_tokens(self): return self.prompt_tokens + self.output_tokens

async def ollama_chat(model: str, messages: list[dict], images: list[str]|None=None,
                      json_mode: bool=False, temperature: float=0.2) -> ModelResult:
    if not settings.enable_ollama:
        return ModelResult("", model, available=False, error="Ollama disabled")
    payload_messages = []
    for i, msg in enumerate(messages):
        item = {"role": msg["role"], "content": msg["content"]}
        if images and i == len(messages)-1:
            item["images"] = images
        payload_messages.append(item)
    payload = {"model": model, "messages": payload_messages, "stream": False,
               "options": {"temperature": temperature}}
    if json_mode: payload["format"] = "json"
    start = time.perf_counter()
    try:
        async with httpx.AsyncClient(timeout=settings.ollama_timeout) as client:
            response = await client.post(f"{settings.ollama_base_url}/api/chat", json=payload)
            response.raise_for_status()
            data = response.json()
        elapsed = (time.perf_counter()-start)*1000
        return ModelResult(data.get("message", {}).get("content", ""), model,
                           int(data.get("prompt_eval_count", 0)), int(data.get("eval_count", 0)),
                           float(data.get("total_duration", 0))/1_000_000 or elapsed, True)
    except Exception as exc:
        return ModelResult("", model, latency_ms=(time.perf_counter()-start)*1000,
                           available=False, error=str(exc)[:300])

async def check_ollama() -> dict:
    try:
        async with httpx.AsyncClient(timeout=2.0) as client:
            r=await client.get(f"{settings.ollama_base_url}/api/tags")
            r.raise_for_status(); data=r.json()
        return {"available":True, "models":[m.get("name") for m in data.get("models", [])]}
    except Exception as exc:
        return {"available":False, "models":[], "error":str(exc)[:180]}

def image_to_base64(path: str) -> str:
    return base64.b64encode(Path(path).read_bytes()).decode("utf-8")
