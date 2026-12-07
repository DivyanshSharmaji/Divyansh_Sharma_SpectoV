# TRS-first implementation matrix

The TRS is the acceptance contract. TMS is the customer-support application that makes the TRS observable in a real workflow.

| TRS stage / requirement | Implemented module | What to show in the demo |
|---|---|---|
| Input | `frontend/src/App.jsx`, `backend/app/main.py` | Customer text plus document/image/audio upload |
| Complexity estimator | `backend/app/services/routing.py` | Inspect auto-detected intent, complexity, risk, retrieval/vision/audio/tool needs |
| Model/tool graph generation | `RoutePlan` in `routing.py` | Show a generated list of permitted graph nodes and reasons |
| At least three computational models/components | `ollama.py`, `files.py`, `retrieval.py`, `engine.py` | Small LLM, large LLM, vision LLM, document extraction, retrieval and order/ticket tools |
| Dynamic routing | `routing.py` + `engine.py` | Compare greeting, return-policy, tracking, invoice, photo complaint and complex cases |
| Execution | `engine.py` | Show actual order, document, vision, retrieval and ticket execution results |
| Confidence estimation | `_verify()` in `engine.py` | Supported / contradicted / unknown claims, evidence score and verifier type |
| Automatic escalation | `engine.py` | Low score or contradiction can trigger one stronger-model retry; high-risk work routes to review |
| Termination | `engine.py`, `MAX_EXECUTION_STEPS` | Show bounded steps and one retry, then stop or hand off |
| Cost/latency tracking | `runs` table, `/api/metrics` | Per request latency, tokens, model calls and local API spend note |
| Self-optimising behaviour | `run_feedback` table, `apply_feedback_optimiser()` | Five negative outcome votes for an intent promote future low-risk requests for that intent to the large model |
| Improvement over fixed pipeline | `/api/benchmark/run` | Same sample questions run adaptive vs fixed-large-model/retrieval/verifier strategy |

## TMS product modules

| TMS feature | Implementation |
|---|---|
| Customer chat | Frontend Customer chat tab |
| Upload invoices/files/images/audio | `/api/upload`; file extraction and optional local transcription |
| Store policy knowledge base | Knowledge base tab and `/api/admin/knowledge` |
| Order management | Orders tab and `/api/orders` |
| Ticket creation | `create_ticket()` and `/api/tickets` |
| Human approval | Support tickets tab and ticket decision API |
| AI performance dashboard | Analytics tab and `/api/metrics` |
| Adaptive/fixed comparison | Analytics tab and `/api/benchmark/run` |

## Flexibility points

- Change model names in `backend/.env`; no frontend changes required.
- Change confidence threshold and max graph steps in `backend/.env`.
- Add an allowed node in the planner and implement its bounded handler in the engine.
- Change retrieval implementation behind `services/retrieval.py` (current MVP uses SQLite FTS5; a semantic Chroma adapter can replace it without changing customer APIs).
- Replace demo order functions with a verified commerce integration behind `lookup_order()` and ticket/action functions.
- Replace the conservative feedback rule with a validated contextual-bandit route policy after enough outcome data exists.

## Known prototype limits

- The complexity estimator is a deterministic feature/rule hybrid, not a separately trained classifier. No user-provided complexity labels are required.
- RAG uses local SQLite FTS5 keyword retrieval, not a vector embedding database in this MVP.
- Audio transcription is optional and requires `requirements-audio.txt` plus a local Whisper model download.
- Image understanding requires the configured Ollama vision model.
- The benchmark's built-in five-case smoke rubric uses keywords. Formal competition claims should use a larger human-reviewed dataset and repeated runs.
- Demo identity/admin routes are not production authentication. Never connect real customer data until the security gaps in `README.md` are closed.


## Updated user interface and usability

- The page header displays the full name: **NeuroRoute: Self-Optimizing AI Inference Architecture**.
- The demo customer is **Divyansh Demo**.
- User-facing model labels are **Small model**, **Large model** and **Vision model**; raw model tags are kept in configuration.
- The website displays all response times in seconds. The backend retains milliseconds for precise calculation and converts them for display.
- The **How it works** page explains each page, model choice, evidence score, escalation, support tickets, feedback and performance in plain language.
- The Support tickets page explains the ticket states and clarifies that approval is simulated and does not send a parcel or refund money.
- Visible buttons have actions; unavailable model capabilities are shown as status text instead of fake controls.
