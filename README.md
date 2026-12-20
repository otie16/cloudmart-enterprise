# CloudMart — Enterprise Microservices Platform

A production-oriented learning platform for an AWS EKS senior DevOps interview project.
Four independently deployable FastAPI services, isolated PostgreSQL databases, Redis,
RabbitMQ events, and a React frontend intended for S3 + CloudFront.

## Architecture
- `auth-service`: registration/login, JWT issuance, password hashing; PostgreSQL.
- `product-service`: catalogue and inventory; PostgreSQL + Redis cache.
- `order-service`: JWT-protected order creation; calls products and payments; PostgreSQL.
- `payment-service`: simulated payment processing; PostgreSQL + RabbitMQ event publishing.
- RabbitMQ: asynchronous `payment.processed` events.
- Redis: product response caching and rate-limit/cache foundation.
- Frontend: Vite + React static application.

Each service has its own Dockerfile, health endpoint, readiness endpoint, metrics endpoint,
configuration via environment variables, and Kubernetes manifests.

## Local run
Requirements: Docker Engine + Docker Compose plugin.

```bash
cp .env.example .env
docker compose up --build
```

Frontend: http://localhost:5173
Auth API: http://localhost:8001/docs
Products API: http://localhost:8002/docs
Orders API: http://localhost:8003/docs
Payments API: http://localhost:8004/docs
RabbitMQ management: http://localhost:15672 (cloudmart / change-me-rabbit)

Seed products:
```bash
curl -X POST http://localhost:8002/products \
  -H 'Content-Type: application/json' \
  -d '{"name":"CloudMart Laptop","description":"14-inch developer laptop","price":1299.99,"stock":20}'
```

Register and login:
```bash
curl -X POST http://localhost:8001/auth/register \
  -H 'Content-Type: application/json' \
  -d '{"email":"dev@example.com","password":"ChangeMe123!"}'

curl -X POST http://localhost:8001/auth/login \
  -H 'Content-Type: application/json' \
  -d '{"email":"dev@example.com","password":"ChangeMe123!"}'
```

Create an order using the returned token:
```bash
curl -X POST http://localhost:8003/orders \
  -H "Authorization: Bearer <JWT>" \
  -H 'Content-Type: application/json' \
  -d '{"items":[{"product_id":1,"quantity":1}]}'
```

## Important engineering notes
- This is an interview/lab application, not a real payment product. Payment processing is simulated.
- Change every secret in `.env` before deployment. Never commit `.env`.
- For AWS, use Secrets Manager or Parameter Store + External Secrets Operator; do not store
  production secrets in Git or plaintext Kubernetes manifests.
- Use separate RDS databases/instances or a properly isolated database-per-service design.
  The local Compose setup uses separate PostgreSQL containers for clear ownership.
- The Kubernetes manifests are starter deployment templates. Before production, add
  ExternalSecrets, network policies, PodDisruptionBudgets, autoscaling, resource tuning,
  TLS, ingress policies, image signing, admission controls, and backup/restore automation.
- The manifests assume images are pushed to ECR and replace `ACCOUNT_ID` / `AWS_REGION`.
- For EKS, use AWS Load Balancer Controller, EBS CSI driver, EKS Pod Identity or IRSA,
  managed node groups or Karpenter, private worker subnets, and VPC endpoints where appropriate.

## Repository layout
```text
services/{auth,products,orders,payments}/
  app/main.py
  Dockerfile
  requirements.txt
  .dockerignore
frontend/
  src/
  Dockerfile
infra/
  k8s/
  docker-compose.yml
```

## Operational endpoints
- `GET /health/live`: process liveness
- `GET /health/ready`: dependency readiness
- `GET /metrics`: Prometheus metrics
- OpenAPI docs: `/docs`

## Next implementation stages
1. Run and test locally.
2. Container hardening and image scanning (Trivy).
3. ECR repositories and GitHub Actions OIDC pipeline.
4. VPC and EKS cluster with private worker nodes.
5. Deploy with Helm/Kustomize, secrets integration and ingress.
6. Prometheus/Grafana/Loki, alerting and SLOs.
7. Failure testing, autoscaling, backup/restore and cost review.
