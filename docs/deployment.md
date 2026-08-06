# Deployment

## Local / Docker

```bash
cp .env.example .env   # fill in real values
# ensure config/token.json and config/contacts.json exist locally (see setup.md)
docker compose -f docker/docker-compose.yml up --build
```

The service is available at `http://localhost:8000`, with a Docker
`HEALTHCHECK` against `/healthz`.

## Production considerations (Deployment Ready checklist)

This project currently ships as **MVP / Development** maturity. Before
calling it Production, address the following:

### 1. Session storage
Replace `src/services/session_store.py`'s in-memory dict with **Redis**
(same get/set/delete-with-TTL interface) so the service can run multiple
workers/instances without losing pending confirmations.

### 2. Secrets management
Move `GOOGLE_CLIENT_SECRET`, `ANTHROPIC_API_KEY`, `SMTP_PASSWORD`, and the
OAuth refresh token out of `.env`/local files and into a managed secrets
store — AWS Secrets Manager, GCP Secret Manager, or HashiCorp Vault.

### 3. Suggested AWS reference architecture

```mermaid
flowchart LR
    Client --> APIGW[API Gateway]
    APIGW --> ALB[Application Load Balancer]
    ALB --> ECS[ECS Fargate service - FastAPI]
    ECS --> Redis[(ElastiCache Redis - session store)]
    ECS --> Secrets[(Secrets Manager)]
    ECS --> GCal[(Google Calendar API)]
    ECS --> SES[(Amazon SES - confirmation email)]
    ECS --> CW[(CloudWatch Logs/Metrics)]
```

- **ECS Fargate**: run the Docker image without managing servers.
- **Application Load Balancer**: TLS termination, routes to ECS tasks, health
  checks against `/healthz`.
- **ElastiCache Redis**: session store once horizontally scaled.
- **Secrets Manager**: OAuth client secret, API keys, SMTP credentials.
- **CloudWatch**: structured logs (already JSON-friendly via
  `src/utils/logger.py`), alarms on error rate/latency.
- **SES**: replace generic SMTP with SES for deliverability + sending
  quota management once volume grows.

### 4. CI/CD
`.github/workflows/ci.yml` already runs lint + tests + Docker build on every
push/PR. Extend with a deploy job (e.g. `aws ecs update-service`) gated on
the `main` branch once an AWS environment exists.

### 5. Zero-downtime deploys
Configure ECS rolling deployments with the existing Docker `HEALTHCHECK` as
the readiness gate.

### 6. Rate limiting
Add a rate limiter (e.g. `slowapi` or an API Gateway usage plan) in front of
`/chat` to control LLM and Calendar API cost under abusive or looping
clients.
