"""Generate k8s manifests for the 14 microservices.

Run from the repo root:  python scripts/gen_k8s_manifests.py
Regenerates k8s/app/<service>.yaml for each service in SERVICES.
"""

from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "k8s" / "app"

NAMESPACE = "jobintel"

SERVICES = [
    ("api-gateway", 8000, "gateway"),
    ("auth", 8001, "auth"),
    ("users", 8002, "users"),
    ("scheduler", 8003, "scheduler"),
    ("company-discovery", 8004, "company-discovery"),
    ("career-monitor", 8005, "career-monitor"),
    ("job-collection", 8006, "job-collection"),
    ("ats-detection", 8007, "ats-detection"),
    ("job-parsing", 8008, "job-parsing"),
    ("ai-processing", 8009, "ai-processing"),
    ("matching", 8010, "matching"),
    ("notifications", 8011, "notifications"),
    ("analytics", 8012, "analytics"),
    ("logs", 8013, "logs"),
]

IMAGE = "docker.io/jobintel/jobintel-services:latest"
CPU_LIMIT = "500m"
MEM_LIMIT = "512Mi"

UPSTREAMS = ",".join(f"{name}:8000" for name, _port, _role in SERVICES)

DEPLOYMENT_TEMPLATE = """apiVersion: apps/v1
kind: Deployment
metadata:
  name: {name}
  namespace: {namespace}
  labels:
    app: {name}
spec:
  replicas: 1
  selector:
    matchLabels:
      app: {name}
  template:
    metadata:
      labels:
        app: {name}
    spec:
      containers:
        - name: {name}
          image: {image}
          imagePullPolicy: IfNotPresent
          ports:
            - containerPort: 8000
              name: http
          envFrom:
            - configMapRef:
                name: jobintel-config
            - secretRef:
                name: jobintel-secrets
          env:
            - name: SERVICE_NAME
              value: "{name}"
            - name: UPSTREAMS
              value: "{upstreams}"
          resources:
            limits:
              cpu: {cpu_limit}
              memory: {mem_limit}
            requests:
              cpu: 100m
              memory: 128Mi
          readinessProbe:
            httpGet:
              path: /health
              port: http
            initialDelaySeconds: 5
            periodSeconds: 10
          livenessProbe:
            httpGet:
              path: /health
              port: http
            initialDelaySeconds: 15
            periodSeconds: 20
"""

SERVICE_TEMPLATE = """apiVersion: v1
kind: Service
metadata:
  name: {name}
  namespace: {namespace}
  labels:
    app: {name}
spec:
  selector:
    app: {name}
  ports:
    - port: 8000
      targetPort: 8000
      name: http
"""


def render(deployment: str, service: str) -> str:
    return f"---\n{deployment}\n---\n{service}\n"


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    for name, _port, _role in SERVICES:
        deployment = DEPLOYMENT_TEMPLATE.format(
            name=name,
            namespace=NAMESPACE,
            image=IMAGE,
            cpu_limit=CPU_LIMIT,
            mem_limit=MEM_LIMIT,
            upstreams=UPSTREAMS,
        )
        service = SERVICE_TEMPLATE.format(name=name, namespace=NAMESPACE)
        (OUT / f"{name}.yaml").write_text(render(deployment, service), encoding="utf-8")
        print(f"wrote k8s/app/{name}.yaml")


if __name__ == "__main__":
    main()
