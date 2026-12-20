# Medical Scripts (readme made by ai)
 
A prescription and refill platform with a tamper-evident audit trail, built as an
exercise in data-intensive systems: a three-node CockroachDB cluster (operator-
managed, replicas spread across labeled zones) behind a FastAPI backend and React
frontend, running on a local three-node Kubernetes cluster.
 
## Architecture
 
```mermaid
graph LR
    B[Browser] --> T[Traefik NodePort 80]
    T -->|"/api"| A[FastAPI x2]
    T -->|"/"| F[React nginx]
    A -->|"TLS app_user"| C[(CockroachDB x3)]
    A -.->|"TLS audit_writer"| C
```
 
- **CockroachDB** — 3 nodes (one per minikube node), CockroachDB operator, TLS via
  operator-generated certs, locality labels (`region=local`, zones `local-a/b/c`)
  driving replica placement.
- **Backend** — FastAPI, argon2, JWT, role-scoped access (patient/doctor/pharmacy),
  conditional-atomic refill dispensing, hash-chained audit log written through a
  least-privilege `audit_writer` user.
- **Ingress** — Traefik (Helm, `helm/traefik-values.yaml`), NodePort 80/443.
 
## Prerequisites
 
docker · minikube · kubectl · helm · cockroach CLI · uv · node ≥ 22 · just · jq
(optional: tilt, pre-commit)
 
## Quickstart (from scratch)
 
```bash
just fullinstall      # everything below, in order, gated and idempotent
# or step by step:
just cluster          # minikube: 3 nodes, containerd, addons, locality labels
just operator-install # cockroachdb operator (pinned chart)
just db-install       # CrdbCluster (k8s/crdb.yaml)
just deploy           # build + load images, traefik, app manifests
just db-init          # docs/schema.sql: schemas, tables, users, grants
just hosts            # medscripts.local -> ingress node IP (sudo)
just verify           # / /api/health /api/db-check all 200
```
 
First run takes ~15 minutes (image pulls + cluster formation). All recipes are
idempotent — re-running converges the cluster to the files.

for development and showing purposes there are two more commands:

```bash
just db-dev-init # generates dev account with full access to db
just db-seed     # seeds the database with ai generated data
```
 
## Development loop
 
```bash
tilt up        # live-reload coding (dashboard: localhost:10350)
just deploy    # deliberate rebuild
just verify    # end-to-end gate
just sql       # cockroach shell (root, via port-forward)
just dbui      # cockroach web UI
just logs      # api logs
```
 
## Layout
 
| path | contents |
|---|---|
| `backend/` | FastAPI app (uv) |
| `frontend/` | React app (vite build, nginx runtime) |
| `k8s/` | kubectl-applyable manifests (crdb, api, frontend, ingress) |
| `helm/` | Helm values files (traefik) |
| `docs/` | schema.sql, decisions.md |
| `certs/` | client certs — **gitignored, never commit** |
 
## Security notes
 
TLS is operator-generated and self-signed — correct for local development,
replace before any real deployment. DB passwords in `k8s/api.yaml` are
development-only. `certs/` is gitignored and gitleaks runs in CI to keep it that
way.
 
See `docs/decisions.md` for the reasoning behind every structural choice.
 