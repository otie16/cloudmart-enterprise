# Architecture decisions and interview talking points

1. Database per service: each service owns its persistence boundary; no cross-service SQL.
   This reduces schema coupling and permits independent evolution. Local lab uses four
   isolated Postgres containers; production can use appropriately isolated RDS databases.
2. Synchronous HTTP for request/response workflows: order service validates catalogue
   items and initiates payment. Apply strict timeouts, retries only for safe/idempotent
   operations, circuit breakers, and correlation IDs before production.
3. Asynchronous RabbitMQ event: payment publishes `payment.processed`. The lab publishes
   after DB commit; production should use the transactional outbox pattern to avoid the
   dual-write failure mode.
4. Redis is a cache, not source of truth. Product cache has a short TTL and is invalidated
   after writes. Cache failure falls back to the database.
5. Secrets are externalized. Local `.env` is development-only; EKS should retrieve secrets
   from AWS Secrets Manager via External Secrets Operator and IRSA/EKS Pod Identity.
6. Health checks distinguish liveness from readiness. Liveness should not fail just because
   a downstream dependency is down; readiness reflects ability to serve traffic.
7. Stateless API containers enable horizontal scaling. Persistent state lives in managed
   data services, not container filesystems.
8. Production hardening backlog: transactional outbox, idempotency keys, stock reservation
   consistency, distributed tracing, structured logs, schema migrations (Alembic), API
   versioning, rate limiting, WAF, network policies, PodDisruptionBudgets, HPA, KEDA,
   backup/restore drills, image signing/SBOM, and SLO-based alerting.
