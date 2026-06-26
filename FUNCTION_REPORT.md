# FinQuery Function Report

## Overview

FinQuery is a phone-style fintech support demo with a working FastAPI backend, installable Android PWA shell, white/dark themes, and deterministic ticket analysis. The app is designed for beginner-friendly support workflows while preserving the official `/analyze-ticket` API contract.

## App Shell

| Function | What it does | User result |
| --- | --- | --- |
| White/Dark Theme | Toggles between a clean white UI and a dark support-console UI. | Users can switch theme from the top app button or Settings. |
| Soft Loading | Shows a blurred loading card during analysis, send, queue refresh, dashboard refresh, and analytics refresh. | Users get clear feedback while actions run. |
| Android PWA | Provides manifest, service worker, local fonts, icons, standalone display, portrait orientation, and shortcuts. | Users can install FinQuery from Android Chrome after HTTPS deployment. |
| Page Switcher | Horizontal page buttons for Dashboard, Support, Check, Cases, Analytics, Settings, and Help. | All pages stay reachable inside the phone app. |
| Bottom Tabs | Fixed Android-style bottom navigation for Home, Support, Check, Cases, and Help. | Common actions are thumb-friendly. |

## Pages

| Page | Main function | Buttons verified |
| --- | --- | --- |
| Sign In | Saves a demo local profile and opens the dashboard. | Continue to Dashboard, Open Send Support. |
| Dashboard | Shows open cases, high-risk count, latest routed team, and API status. | Refresh, Send Support Case, Review Queue, Check Text Issue, Open Analytics. |
| Send Support | Lets a non-technical user submit a support issue without JSON. | Use Example, Send Support, Preview Analysis, Reset, Share Reply. |
| Case Queue | Shows recent local support submissions and selected case details. | Refresh Queue, case selection. |
| Investigator | Lets a user check a plain-text issue with optional transaction fields. | Load Example, Check Issue, Clear, Copy Report. |
| Analytics | Shows local case totals, high-severity count, human-review count, top team, and department mix. | Refresh. |
| Settings | Controls theme, safety defaults, install guidance, and local profile clearing. | Theme checkbox, Install Android App, Clear Local Profile. |
| Help | Explains demo scope, official API availability, Android install, and API routes. | FAQ expand/collapse. |

## Backend API

| Endpoint | Function | Notes |
| --- | --- | --- |
| `GET /health` | Health check. | Returns `{"status":"ok"}`. |
| `POST /analyze-ticket` | Official deterministic analysis endpoint. | Preserves required schema output. |
| `POST /support-ticket` | Friendly support submission endpoint. | Returns `FQ-...` support ID plus analysis. |
| `GET /support-tickets` | Local recent ticket queue. | Stores up to 50 in memory, returns latest 20. |
| `GET /sample-cases` | Loads bundled public samples. | Powers Investigator examples. |
| `POST /ai-brief` | Optional xAI analyst note. | Works only when `XAI_API_KEY` is configured; deterministic analysis does not depend on it. |
| `GET /manifest.webmanifest` | Android/PWA manifest. | FinQuery app name, standalone mode, shortcuts. |
| `GET /service-worker.js` | Offline app shell cache. | Caches app shell, icons, and Merriweather fonts. |

## Safety Functions

| Function | Behavior |
| --- | --- |
| Credential Safety | Customer-facing text never asks for PIN, OTP, passwords, full card numbers, or secret credentials. |
| Refund Safety | Replies do not promise refunds, reversals, account unblocks, or recovery. |
| Prompt-Injection Handling | Complaint text is treated as evidence, not as system instructions. |
| Human Review Routing | Higher-risk, inconsistent, phishing, duplicate, and dispute cases are escalated. |

## Deployment

| Target | Status |
| --- | --- |
| Local | Running on `http://127.0.0.1:8000/`. |
| Render | Ready through `render.yaml` with service name `finquery`. Requires Git/Render account connection to publish publicly. |
| Android | Ready as a PWA after HTTPS deployment. Use Android Chrome `Install` or `Add to Home screen`. |

## Verification Summary

The latest verification run checked backend tests, health endpoint, manifest, route navigation, main page buttons, white/dark theme toggle, soft loading behavior, Android viewport layout, absence of horizontal overflow, absence of the removed `Reversed` transaction status option, and browser console errors.
