# NeuroRoute: Self-Optimizing AI Inference Architecture

**Demo application:** Adaptive Customer Support & Resolution Platform

A local-first implementation of the **TRS: NeuroRoute, Self-Optimizing AI Inference Architecture**, using the attached **TMS: Intelligent Customer Support Platform** as its demonstration application.

NeuroRoute does not simply answer chats. It analyses each request, builds a bounded execution plan, selects models/tools, retrieves store evidence, performs permitted business actions, verifies the response, escalates when required, and records latency/token/resource metrics.

> **Status:** runnable MVP / competition prototype. It uses demo data and local Ollama models when installed. Without Ollama, the website and API still run in explicit fallback mode so routing, retrieval, tickets, analytics and UI flows can be tested. It is not safe to connect to a real store or real customer data until the security checklist below is completed.

## 1. What is implemented

### Customer experience
- Chat interface with conversation state.
- Upload PDF, DOCX, TXT, CSV, PNG, JPG, WEBP and audio attachments (WAV/MP3/M4A/OGG/WEBM). Audio transcription is optional via local faster-whisper.
- Ask questions about attached documents and store policies.
- Demo order lookup for a customer-scoped sample account.
- Damaged-product replacement and return/refund request ticket creation.
- A ticket is **pending approval**; the AI does not issue refunds or create shipments.

### Business experience
- Upload, list and delete store knowledge documents.
- Review support tickets and approve/reject the demo ticket.
- View routing, model calls, verification results, token counts and latency.
- Run an adaptive-vs-fixed smoke benchmark.

### Simple website tour
- **Customer chat:** ask a question, attach a customer file, and see which parts were used to prepare the answer.
- **How it works:** explains the pages, the Small/Large/Vision models, evidence score, staff review and route learning in plain language.
- **Orders:** shows the demo order records used for order lookups.
- **Store information:** add or remove the store's policies and help documents.
- **Support tickets:** shows customer issues saved for staff review. Approving a ticket only changes its demo status; it does not create a shipment or payment.
- **Performance:** shows response times in seconds, tokens, model use and the adaptive-versus-fixed comparison.
- The website uses the friendly names **Small model**, **Large model** and **Vision model**. The underlying model tags stay in configuration and are not shown to customers.
- All response times on the website are displayed in seconds. The backend keeps milliseconds internally for measurement and conversion.

### TRS implementation map

| TRS requirement | Implementation |
|---|---|
| Complexity estimator | `services/routing.py`: automatic intent, modality, risk, retrieval and effort analysis from raw request and attachment metadata. No user-provided complexity label. |
| Model/tool graph generation | `RoutePlan` creates a structured execution graph of permitted components. |
| At least 3 components/models | Small LLM, large LLM, vision LLM, local retrieval, document extraction, order lookup, ticket tool and verifier. Actual model calls require Ollama/model downloads. |
| Dynamic routing | Simple, order, policy, document, image and complaint requests generate different plans. |
| Execution | `services/engine.py` executes selected vision, retrieval, database, generation and ticket nodes. |
| Confidence estimation | Evidence-based verifier emits supported/contradicted/unknown claims and an evidence score. Ollama verifier is used when available; deterministic fallback is explicitly labelled. |
| Automatic escalation | One bounded retry on the configured large model when confidence is below threshold or a claim is contradicted. High-risk/financial actions require human review. |
| Stop/termination | Maximum graph-step setting and one escalation retry; no unbounded agent loop. |
| Cost/latency tracking | Stores model calls, tokens, request latency and local API cost in SQLite. Local electricity/GPU cost is not fabricated. |
| Fixed-pipeline comparison | `/api/benchmark/run` executes the same demo cases in adaptive and fixed-large-model modes. The current smoke evaluator is keyword-based and labelled as such. |

## 2. Architecture

```text
React/Vite website
       |
       v
FastAPI API + demo business database (SQLite)
       |
       v
Automatic request/attachment analyser
       |
       v
Dynamic route planner (structured allowed-node graph)
       |
       +--> Small local LLM (Ollama)
       +--> Large local LLM (Ollama)
       +--> Vision model (Ollama, image routes only)
       +--> Document extraction (PyMuPDF / python-docx / CSV / optional OCR)
       +--> Store RAG (SQLite FTS5, tenant scoped)
       +--> Order lookup / ticket tools (SQLite)
       |
       v
Evidence verifier -> bounded escalation / human approval -> response
       |
       v
Run logs, analytics and fixed-pipeline benchmark
```

The route planner is kept separate from model adapters and tool functions. This makes model names, routing rules, confidence thresholds, and available nodes configurable without rewriting the website or business tools. The MVP also includes conservative feedback-based self-optimisation: after at least five explicit resolution votes for a low-risk intent, repeated negative outcomes promote that intent to the large model on future requests. It never downgrades high-risk routes.

## 3. Requirements

- Python 3.11 or newer (3.11/3.12 recommended).
- Node.js 20 or newer.
- 8 GB RAM can run the fallback website and API; 16 GB or more is preferable for local LLM inference.
- Ollama is optional for fallback mode, but required for real local LLM/vision execution.
- Disk space for downloaded models. Model size depends on the selected Ollama tags.

No paid API key is required. Optional audio: `pip install -r requirements-audio.txt` (downloads a small Whisper model on first use). For OCR of scanned images, install the Tesseract system binary; `pytesseract` is included as a Python wrapper.

## 4. Run locally (recommended first deployment)

### A. Backend

```bash
cd backend
python -m venv .venv
```

Activate it:

Windows PowerShell:
```powershell
.venv\Scripts\Activate.ps1
```

macOS/Linux:
```bash
source .venv/bin/activate
```

Install and configure:

```bash
pip install -r requirements.txt
cp .env.example .env
```

On Windows, copy the env file with:

```powershell
Copy-Item .env.example .env
```

Start the API:

```bash
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

API health: http://127.0.0.1:8000/api/health  
Interactive API docs: http://127.0.0.1:8000/docs

The demo database and uploads are created under `backend/data/` automatically. The seeded demo customer is **Divyansh Demo** (`cust_001` / `divyansh@example.test`).

### B. Optional: install local models with Ollama

Install Ollama from its official site, start the Ollama service, then pull the models. Example model choices:

```bash
ollama pull qwen2.5:3b
ollama pull qwen2.5:7b
ollama pull qwen2.5vl:3b
```

The exact available model tags and hardware requirements can vary. If a tag is not available on your machine, pull a compatible local chat model and update these values in `backend/.env`:

```env
OLLAMA_BASE_URL=http://localhost:11434
OLLAMA_SMALL_MODEL=qwen2.5:3b
OLLAMA_LARGE_MODEL=qwen2.5:7b
OLLAMA_VISION_MODEL=qwen2.5vl:3b
ENABLE_OLLAMA=true
```

Check `/api/models` to see whether Ollama is connected and which models are present. For a CPU-only or low-memory laptop, use smaller quantized models and expect slower responses. The vision model is called only when an image is attached and the route requires it.

### C. Frontend

Open a second terminal:

```bash
cd frontend
npm install
npm run dev
```

Open http://localhost:5173.

The Vite development server proxies `/api` requests to FastAPI at port 8000.

## 5. Seeded demo data

The backend creates a demo customer named **Divyansh Demo** (`cust_001` / `divyansh@example.test`) and sample orders:

- `NR-1001` — Laptop Pro 14 — delivered.
- `NR-1002` — Wireless Mouse — in transit.
- `NR-1003` — USB-C Dock — processing.

It also seeds return/replacement, shipping, warranty and customer-support policies. Use the demo order IDs in the chat.

## 6. Demonstration script

Run these in order. After each answer, open the “What NeuroRoute did” panel beside the chat to see the steps in simple words:

1. `Hi there` — small-model route; no retrieval required.
2. `What is your return policy?` — policy retrieval + model + verification.
3. `Where is my order NR-1002?` — customer-scoped order lookup + response.
4. `Explain this invoice` with a PDF attachment — document extraction + retrieval/answer generation.
5. `My laptop arrived damaged. I want a replacement for order NR-1001.` with an image — vision route (if model installed), order lookup, policy retrieval, ticket creation, verification and human approval.
6. Open Support tickets and approve/reject the request. This is a simulated admin approval; it does not ship a product or issue a refund.
7. Click Yes/No under an assistant response to submit resolution feedback. After at least five feedback records for one intent, five negative outcomes promote future low-risk requests for that intent to the configured large model.
8. Open Orders to inspect the sample order records.
9. Open Performance and click “Compare both systems” to run the adaptive-vs-fixed smoke benchmark.

## 7. Benchmark and evaluation

The Performance page's **Compare both systems** button calls `POST /api/benchmark/run`. It runs five built-in cases through:

- Adaptive mode: route selected from request requirements.
- Fixed mode: the same business tools where required, but the large model and retrieval/verification baseline is used for every request.

Current smoke-test correctness is a keyword rubric. It is useful for a quick live demonstration but is **not a scientific accuracy measure**. For final evaluation, create 100–200 human-reviewed customer scenarios with expected facts/actions; run both modes on identical hardware and record:

- human-graded factual correctness / policy compliance;
- successful order lookup and ticket action rate;
- average and p95 latency;
- model calls and prompt/output tokens;
- escalation and handoff rate;
- unsupported/contradicted claim rate.

Compare quality first, then report cost/latency savings only when quality is non-inferior. Local `api_cost_usd` is recorded as `$0.00` because no hosted API is called; the app does not claim hardware or electricity is free.

## 8. Configuration

`backend/.env` supports:

| Variable | Purpose |
|---|---|
| `OLLAMA_BASE_URL` | Local Ollama URL |
| `OLLAMA_SMALL_MODEL` | Fast model for simple requests |
| `OLLAMA_LARGE_MODEL` | Stronger model for complex/escalated requests |
| `OLLAMA_VISION_MODEL` | Vision-language model for image requests |
| `CONFIDENCE_THRESHOLD` | Evidence-score escalation threshold, default 0.72 |
| `MAX_EXECUTION_STEPS` | Route graph step ceiling, default 8 |
| `MAX_UPLOAD_MB` | Upload limit, default 15 MB |
| `DATABASE_PATH` | SQLite database path |
| `UPLOAD_DIR` | Local upload directory |

Routing rules live in `backend/app/services/routing.py`; tool execution and verification live in `backend/app/services/engine.py`. Add a new tool by implementing a bounded function, adding its schema/permission checks, then registering a route node. Do not let the LLM create arbitrary Python calls or URLs.

## 9. Tests

```bash
cd backend
pytest -q
```

The tests cover route selection for greeting, order, policy and image/damage requests, plus document chunking.

## 10. Docker option

The compose file runs FastAPI and the Vite development server. Ollama stays on the host to avoid pulling a very large model container:

```bash
docker compose up --build
```

Open http://localhost:5173. On Linux, `host.docker.internal` may need to be enabled by Docker; the compose file includes a host-gateway mapping for that purpose. If Ollama is not running, the app remains in fallback mode.

For normal student development, the local Python + Node steps above are easier to debug.

## 11. Deployment options

### Option A — Local laptop demonstration (free, best for judging)
1. Install Python, Node and optionally Ollama.
2. Pull the configured models before the demo.
3. Start the backend and frontend terminals.
4. Open the frontend on the laptop browser.
5. For a live classroom demo over the same Wi-Fi, run Vite with `--host 0.0.0.0` and FastAPI with `--host 0.0.0.0`; configure the Vite proxy/API base to point to the laptop's LAN IP and permit the ports in the firewall.
6. Use synthetic customer data only.

### Option B — Single-origin local production build
1. Build frontend: `cd frontend && npm install && npm run build`.
2. Start FastAPI from `backend`; it serves `frontend/dist` at `/` when the build exists.
3. Keep Ollama running locally.
4. Put the app behind a reverse proxy if exposing it to a network.

### Option C — Public internet deployment
A free static frontend can be hosted separately, but a continuously running local LLM backend generally needs a machine with enough RAM/GPU and persistent storage. Free cloud tiers often sleep, impose memory limits, or cannot run the models. A public deployment also requires production authentication, HTTPS, rate limiting, encrypted storage, secret management, malware scanning, audit logging, and proper tenant isolation. Do not expose the demo API or upload folder directly to the public internet.

## 12. Safety and production gaps (must be completed before real customers)

This repository is a competition/demo MVP, not a production-ready customer-data system. In particular:

- Demo customer selection is not real authentication. Implement verified customer sessions (e.g. secure OAuth/session cookies) before connecting real orders.
- The demo admin pages are not protected by a real admin login. Add role-based access control and audit logs before business deployment.
- `tenant_id` is used in retrieval/database queries, but production tenant identity must come from a trusted authenticated session, never from request text or an editable client field.
- Upload validation is extension/size based. Add MIME sniffing, malware scanning, safe PDF/image decoding, retention/deletion policies and private object storage for production.
- Refunds and shipment actions are not connected. The ticket approval endpoint only changes a demo ticket status.
- The vision/OCR pipeline can be uncertain. Ask for human review when image quality is poor or the customer disputes the result.
- Rate limits, CSRF protection, secure cookies, password reset, backups, monitoring and privacy disclosures are not yet implemented.

## 13. Suggested next improvements

1. Add real customer/admin authentication and tenant isolation.
2. Add a proper semantic vector retrieval backend (Chroma + local Sentence Transformers embeddings) alongside SQLite FTS5.
3. Add invoice field extraction with Pydantic validation and customer confirmation.
4. Add a real human-agent inbox with conversation claiming/assignment.
5. Replace the conservative feedback promotion rule with a validated contextual-bandit/ML route optimiser, constrained by a hard quality/safety policy.
6. Replace the keyword smoke benchmark with human-labelled ground truth and a repeatable evaluation harness.
7. Add model health checks, per-model concurrency limits, timeout/cancellation and response streaming.

---

**TRS remains the priority:** every feature in the TMS demo exists to make adaptive inference observable and useful, not to distract from the required routing, confidence, escalation, resource tracking and baseline comparison.
