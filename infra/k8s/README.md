# Kubernetes deployment scaffold

These manifests are a deployment scaffold, not a production certification or a one-command managed-cloud installation. The API and worker depend on externally managed PostgreSQL and Redis. The front end and Nginx gateway are separate Deployments, and Kubernetes Services provide in-cluster service discovery.

## Before applying

1. Build and push the backend image as `ghcr.io/<owner>/paytm-galla-api:6.1.0` and the frontend image as `ghcr.io/<owner>/paytm-galla-frontend:6.1.0`. Update image names in the manifests if using another registry.
2. Create a `galla-runtime-secrets` Secret in the target namespace. Required keys: `DATABASE_URL`, `READ_REPLICA_URL`, `REDIS_URL`, `GALLA_SIGNING_KEY_PEM`, `META_APP_SECRET`, `META_VERIFY_TOKEN`, `QSTASH_CURRENT_SIGNING_KEY`, `QSTASH_NEXT_SIGNING_KEY`, `QSTASH_CALLBACK_URL`, `GALLA_INTERNAL_API_TOKEN`, `GALLA_CRON_TOKEN`, `META_WA_ACCESS_TOKEN`, `META_WA_PHONE_NUMBER_ID`, `QSTASH_TOKEN`, and `QSTASH_DESTINATION_URL`. Use an approved secret manager/CSI integration in a real deployment; do not commit secret YAML.
3. Provision PostgreSQL primary/replica topology, backups, TLS, network policy, Redis/Valkey, external ingress/WAF, observability and KMS/HSM-backed signing. Use distinct credentials and least-privilege database roles.
4. Replace `https://galla.example` in the ConfigMap with the approved origin and configure the QStash callback URL to the public HTTPS route.

Apply the manifests:

```bash
kubectl apply -f infra/k8s/runtime-config.yaml
kubectl apply -f infra/k8s/deployment-service-hpa.yaml
kubectl apply -f infra/k8s/worker-deployment.yaml
kubectl apply -f infra/k8s/frontend-gateway.yaml
kubectl apply -f infra/k8s/cronjob.yaml
```

## Important state boundary

The transactional idempotency, webhook inbox, outbox and KFS artifact tables use PostgreSQL. The prototype's Merkle audit ledger, several engineering labs, in-memory merchant profiles and demo saga account store still use local process/filesystem state. The API Deployment uses `emptyDir` for that local state, so those records are not durable across pod replacement and are not shared across replicas. Before any real pilot, move those stores to audited shared persistence and use managed coordination; do not treat this manifest as a ready-to-run live lending deployment.

The sample cron trigger is protected by `GALLA_CRON_TOKEN`. Kubernetes `timeZone` support depends on the cluster version. Adjust the schedule only after partner/compliance approval.
