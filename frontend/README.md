# FormGuard frontend

Start the FastAPI backend using the [Windows setup steps](../README.md#run-locally).
In PowerShell from this directory:

```powershell
npm.cmd ci
npm.cmd run dev -- --host 127.0.0.1 --port 5173 --strictPort
```

The client defaults to `http://127.0.0.1:8000`. Copy `.env.example` to
`.env.local` to set `VITE_API_URL` explicitly, and restart Vite after a change.
The backend allows both local origins on port 5173 by default. Vite embeds the
backend URL during production builds, so set it before building. Keep
credentials out of all `VITE_` variables.

```powershell
npm.cmd test
npm.cmd run lint
npm.cmd run build
```

The production output is in `dist/`. The normal development and production
commands use the real backend: questionnaire, document upload and review,
`POST /sessions/{id}/check` (R1–R11), evidence with highlighted source pages,
attestation-based corrections, stale-result handling and session deletion.

Run `npm.cmd run dev:mock` or `npm.cmd run build:mock` for the older fictional
ASHA demo. The checked-in `.env.mock` enables it in Vite's `mock` mode. Use
fictional SPECIMEN files in that mode. Real mode never falls back to mock
findings if the check fails. See the [API contract](../docs/api_contract.md) for
payloads, authentication, check responses and evidence coordinates.
