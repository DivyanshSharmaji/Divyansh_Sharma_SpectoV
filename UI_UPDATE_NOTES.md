# NeuroRoute UI update notes

This revision focuses on making the demonstration easy to understand while keeping the TRS behaviour visible.

## What changed

- The page header and browser tab use the exact title: `NeuroRoute: Self-Optimizing AI Inference Architecture`.
- The demo customer is `Divyansh Demo` in both the UI and seeded database.
- The website uses the friendly model names `Small model`, `Large model` and `Vision model`. Actual local model tags remain in backend configuration.
- The `How it works` page now explains each website page, accepted uploads, automatic model/tool choice, confidence checking, escalation, support-ticket decisions, feedback learning and performance measures.
- The Support tickets page explains what a ticket is, why it is created and what each status means. Approval is only a demo status change; no real refund or shipment is triggered.
- All displayed response durations are converted to seconds. Milliseconds remain an internal backend measurement unit for precise calculations.
- The Performance page shows answer time, token use, AI service cost, stronger-model use, available components and adaptive-versus-fixed comparison.
- The AI service cost is shown as zero for this local-only version because it does not call a paid hosted model API. Electricity and local hardware use are not included.
- The chat upload control resets after selecting files, so the same file can be selected again in a later message.
- The benchmark continues to avoid creating real support tickets while it tests its sample cases.
- UI text and common controls were made larger and the guide uses colour-coded cards to make the steps easier to follow.

## Checks completed

- Python backend compile check passed.
- Existing backend test suite: 7 tests passed.
- Frontend JSX/JS syntax parsing passed for `App.jsx`, `main.jsx` and `vite.config.js`.
- API smoke checks passed for health, model status, orders, tickets, knowledge files, metrics and chat.
- A damaged-product example created a ticket; approving it changed the ticket status as expected.
- The benchmark ran five cases and did not add tickets to the ticket list.
- All JSX button elements have click handlers. Buttons are disabled only while an action is running or after a one-time feedback vote has been recorded.

## Build check limitation

A full Vite production build could not be run in this environment because npm could not reach `registry.npmjs.org` (`EAI_AGAIN`). The project source is included. On a machine with npm registry access, run `npm install` and `npm run build` inside `frontend`.

## Demo limitations

This remains a local demo, not a production customer-support service. It uses seeded sample data, local model tags and simulated approval. Add real login, role permissions, file scanning, tenant isolation, secure hosting and authorised commerce integrations before using real customer information or taking real business actions.
