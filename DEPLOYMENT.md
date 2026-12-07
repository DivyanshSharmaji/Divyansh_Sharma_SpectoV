# NeuroRoute deployment checklist

## 1. Prepare the machine

Install Python 3.11+, Node.js 20+, Git (optional), and Ollama (optional but needed for live local model inference). For meaningful local LLM performance, 16 GB RAM is a practical starting point; smaller systems can run the fallback demo and may use smaller/quantized models.

## 2. Start local model runtime

Start Ollama, then pull the configured models:

```bash
ollama pull qwen2.5:3b
ollama pull qwen2.5:7b
ollama pull qwen2.5vl:3b
```

Update `backend/.env` if you choose different tags. Verify with `ollama list`.

Optional audio support:

```bash
cd backend
pip install -r requirements-audio.txt
```

The first audio transcription downloads the Whisper `tiny` model. Optional image OCR also needs the Tesseract system executable installed on the OS.

## 3. Start backend

```bash
cd backend
python -m venv .venv
# Windows: .venv\Scripts\Activate.ps1
# macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
# Copy .env.example to .env, then edit model names if needed
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

Verify:

- `http://127.0.0.1:8000/api/health`
- `http://127.0.0.1:8000/api/models`
- `http://127.0.0.1:8000/docs`

## 4. Start website

In a second terminal:

```bash
cd frontend
npm install
npm run dev
```

Open `http://localhost:5173`.

## 5. Demo acceptance sequence

1. Ask `Hi there`: confirm only the small-model route is planned.
2. Ask `What is your return policy?`: confirm retrieval and verification appear.
3. Ask `Where is my order NR-1002?`: confirm the order tool returns the seeded record.
4. Upload a sample invoice/PDF or TXT and ask a question: confirm document extraction and retrieval.
5. Upload a product photo and request a replacement for `NR-1001`: confirm the vision component is selected (live inference requires the vision model), the order and policy checks run, and a ticket is created in `pending_approval`.
6. Open Support tickets and approve/reject the ticket. This is a simulated approval only.
7. Use Yes/No feedback on responses. After five negative feedback records for one low-risk intent, observe the route optimiser promote future requests for that intent to the large model.
8. Open Performance and click “Compare both systems” to run the adaptive-vs-fixed benchmark.

## 6. Local production-style build

```bash
cd frontend
npm install
npm run build
cd ../backend
uvicorn app.main:app --host 127.0.0.1 --port 8000
```

When `frontend/dist` exists, FastAPI serves the built website from `/` and the API from `/api/*`.

## 7. Same-Wi-Fi classroom demo

Run the API with `--host 0.0.0.0`. Run Vite with `npm run dev -- --host 0.0.0.0`. Set `VITE_API_PROXY` to the laptop's LAN IP plus `:8000` if Vite runs on another machine. Allow ports 5173 and 8000 through the laptop firewall. Use only seeded/demo data.

## 8. Before real public deployment

Do not expose this MVP as-is. Add real customer and admin authentication, secure session cookies, tenant authorization based on verified identity, role-based permissions, HTTPS, rate limiting, CSRF protection, safe file scanning, encrypted storage, backups, retention controls, audit logs and provider integrations. The demo customer ID and admin endpoints are not secure identity checks. Refund and shipment operations are not connected to a real commerce/payment carrier.


## Plain-language website guide

The website includes a **How it works** page. Use it during the demo to explain what each page does, how the Small model, Large model and Vision model are selected, how the evidence score is formed, when a stronger model is tried, and how staff review works. Response times on the website are shown in seconds.

The **Support tickets** page explains the ticket process: a customer problem is saved, staff review it, and staff approve or decline the next step. This demonstration does not connect to a real shipping or payment service.
