# Azure Container App preparation

This change adds a public bootstrap API and infrastructure declarations.
It does not deploy resources, build/publish an image to a registry, or connect
the collectors and PostgreSQL to the API.

## Service

- GET / returns a fixed service identifier and status.
- GET /healthz returns HTTP 200 with {"status":"ok"}.
- No business data, credentials, database access, collection jobs, API schema,
  or interactive documentation are exposed.
- Uvicorn listens on 0.0.0.0:8000 as UID 10001. Access logging and proxy-header
  trust are disabled; add trusted proxy configuration when application behavior
  needs forwarded URLs or client addresses.
- All health probes currently measure process availability because there are
  no external dependencies. Add a separate readiness check when integrating any.

From the repository root:

```sh
python -m pip install -r apps/api/requirements.txt 'httpx>=0.27,<1'
python -m unittest discover -s tests -p 'test_api.py' -v
python -m uvicorn apps.api.main:app --host 127.0.0.1 --port 8000
```

For Docker, use the API directory as the build context:

```sh
docker build --tag oie-api:local apps/api
docker run --rm --publish 127.0.0.1:8000:8000 oie-api:local
```

No secret environment variables are required. The Docker context allowlist
includes only the Dockerfile, API source, and its requirements.

## Infrastructure

infra/azure/main.bicep has subscription scope and declares:
- A new resource group named itstudio-oie in westeurope.
- A Consumption Container Apps environment named itstudio-oie-api-env.
- A Container App named itstudio-oie-api, port 8000, public HTTPS ingress.
- A Log Analytics workspace with 30-day retention and environment diagnostics.
- Startup, readiness, and liveness probes at /healthz.
- HTTP scaling from zero to two replicas, with concurrency target 20.
  Scaling to zero can cause a cold start.

The image is a required parameter with no fallback image. Supply a publicly
pullable Linux/amd64 image built from apps/api, pinned by SHA-256 digest.
Private registry authentication is intentionally not configured; private ACR
requires a separately reviewed managed identity and registry access configuration.
Do not place registry passwords or application secrets in parameter files.

Use a standalone Bicep CLI for offline syntax/type checks:

```sh
bicep lint infra/azure/main.bicep
bicep build infra/azure/main.bicep --outfile /tmp/oie-template.json
```

The Container App checks workflow runs API tests, a Docker health/non-root
smoke test, and Bicep lint/compilation. It has read-only repository permissions
and no Azure login, publishing, deployment, or role assignment steps.

## Pending before an approved deployment

1. Confirm the target development subscription and deployment identity.
2. Build and publish the image through the application's approved process,
   record its digest, and supply containerImage.
3. Review the exact Bicep diff and costs (Consumption compute and log ingestion).
   The selected identity needs approved subscription resource-group creation
   and resource deployment permissions. Provider registrations, region quota,
   names, and policy compatibility remain unverified.
4. Use a separately approved deployment pipeline with main.bicep at subscription
   scope. Keep its deployment-record location in westeurope. Defaults select
   itstudio-oie and westeurope; containerImage has no default.
5. Verify the resulting endpoint and health probes, HTTP-to-HTTPS behavior,
   image pull, scaling, and log delivery in Azure.

No Azure resources have been created or inspected for this preparation.
Local execution was unavailable when authoring this change; CI results must
be reviewed before merge. No compilation, Docker run, or live acceptance is
claimed until the corresponding checks have actually completed.

References: [FastAPI Docker](https://fastapi.tiangolo.com/deployment/docker/),
[Container App schema](https://learn.microsoft.com/azure/templates/microsoft.app/2025-01-01/containerapps),
[Container Apps logging](https://learn.microsoft.com/azure/container-apps/log-options).
