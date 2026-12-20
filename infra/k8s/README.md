# Kubernetes deployment notes

Apply namespace, create Secrets through External Secrets Operator (recommended), then apply
service manifests. Do not create production secrets from committed YAML.

Example:
```bash
kubectl apply -f namespace.yaml
kubectl apply -f auth-service.yaml -f product-service.yaml -f order-service.yaml -f payment-service.yaml
```

Each `cloudmart-<service>-secrets` Secret must contain the service-specific DATABASE_URL;
auth and orders also require JWT_SECRET. Product requires REDIS_URL. Payment requires
RABBITMQ_URL. Orders requires PRODUCT_SERVICE_URL and PAYMENT_SERVICE_URL.
Use ExternalSecret resources backed by AWS Secrets Manager in the real EKS deployment.

The frontend is built as static files and should be uploaded to a private S3 bucket served
through CloudFront with Origin Access Control (OAC), HTTPS redirect, response headers policy,
and invalidation/deployment automation. Do not expose the S3 bucket publicly.
