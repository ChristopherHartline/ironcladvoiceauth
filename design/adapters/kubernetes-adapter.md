# Kubernetes Provider Adapter

Complete mapping specification for translating abstract CaaS primitives to Kubernetes resources.

## Overview

The Kubernetes adapter differs from cloud providers - it deploys workloads to **existing** Kubernetes clusters rather than provisioning infrastructure. This is ideal for on-premises deployments or managed Kubernetes services (AKS, GKE, EKS).

**Provider**: `hashicorp/kubernetes` v2.x+ and `hashicorp/helm` v2.x+
**Authentication**: Kubeconfig or service account
**Target**: On-premises clusters, managed Kubernetes

---

## Key Differences from Cloud Providers

| Aspect | Cloud (Azure/GCP) | Kubernetes |
|--------|-------------------|------------|
| Compute | Provision VMs | Deploy Pods/Deployments |
| Storage | Managed disks/buckets | PersistentVolumes (pre-existing) |
| Database | Managed services | Operators (CloudNativePG, etc.) |
| Network | Virtual networks | Services, Ingress, NetworkPolicies |
| Scaling | VM scale sets | HorizontalPodAutoscaler |

---

## Compute Primitive → Kubernetes Deployments

### Size Mappings (Resource Requests/Limits)

| Abstract Size | CPU Request | CPU Limit | Memory Request | Memory Limit |
|---------------|-------------|-----------|----------------|--------------|
| micro | 100m | 200m | 128Mi | 256Mi |
| small | 250m | 500m | 512Mi | 1Gi |
| medium | 1000m (1 CPU) | 2000m | 2Gi | 4Gi |
| large | 2000m | 4000m | 8Gi | 16Gi |
| xlarge | 4000m | 8000m | 16Gi | 32Gi |
| xxlarge | 8000m | 16000m | 32Gi | 64Gi |

### Container Images by OS

```python
K8S_CONTAINER_IMAGES = {
    'linux': {
        'ubuntu': 'ubuntu:22.04',
        'alpine': 'alpine:3.18',
        'debian': 'debian:11',
        'nginx': 'nginx:1.25-alpine',
        'python': 'python:3.11-slim',
        'node': 'node:20-alpine'
    },
    # Windows containers require Windows nodes
    'windows': {
        'server-core': 'mcr.microsoft.com/windows/servercore:ltsc2022',
        'nano-server': 'mcr.microsoft.com/windows/nanoserver:ltsc2022'
    }
}
```

### Terraform Resource Mapping

```hcl
# Abstract compute primitive
compute:
  name: "app-server"
  type: container
  size: medium
  os: linux
  scaling:
    min_instances: 2
    max_instances: 10

# Translates to:
resource "kubernetes_deployment" "app_server" {
  metadata {
    name      = "app-server"
    namespace = kubernetes_namespace.app.metadata[0].name

    labels = {
      app = "app-server"
    }
  }

  spec {
    replicas = 2

    selector {
      match_labels = {
        app = "app-server"
      }
    }

    template {
      metadata {
        labels = {
          app = "app-server"
        }
      }

      spec {
        container {
          name  = "app"
          image = var.container_image

          resources {
            requests = {
              cpu    = "1000m"
              memory = "2Gi"
            }
            limits = {
              cpu    = "2000m"
              memory = "4Gi"
            }
          }

          port {
            container_port = 8080
            name           = "http"
          }

          env {
            name  = "DATABASE_HOST"
            value = "${kubernetes_service.app_db.metadata[0].name}.${kubernetes_namespace.app.metadata[0].name}.svc.cluster.local"
          }

          liveness_probe {
            http_get {
              path = "/health"
              port = 8080
            }
            initial_delay_seconds = 30
            period_seconds        = 10
          }

          readiness_probe {
            http_get {
              path = "/ready"
              port = 8080
            }
            initial_delay_seconds = 5
            period_seconds        = 5
          }
        }
      }
    }
  }
}

# Service for internal access
resource "kubernetes_service" "app_server" {
  metadata {
    name      = "app-server"
    namespace = kubernetes_namespace.app.metadata[0].name
  }

  spec {
    selector = {
      app = "app-server"
    }

    port {
      name        = "http"
      port        = 80
      target_port = 8080
    }

    type = "ClusterIP"
  }
}

# Horizontal Pod Autoscaler
resource "kubernetes_horizontal_pod_autoscaler_v2" "app_server" {
  metadata {
    name      = "app-server-hpa"
    namespace = kubernetes_namespace.app.metadata[0].name
  }

  spec {
    scale_target_ref {
      api_version = "apps/v1"
      kind        = "Deployment"
      name        = kubernetes_deployment.app_server.metadata[0].name
    }

    min_replicas = 2
    max_replicas = 10

    metric {
      type = "Resource"
      resource {
        name = "cpu"
        target {
          type                = "Utilization"
          average_utilization = 70
        }
      }
    }

    metric {
      type = "Resource"
      resource {
        name = "memory"
        target {
          type                = "Utilization"
          average_utilization = 80
        }
      }
    }
  }
}
```

### GPU Support (if cluster has GPU nodes)

```hcl
# Abstract compute with GPU
compute:
  name: "ml-server"
  size: large
  gpu:
    enabled: true
    type: standard

# Translates to:
resource "kubernetes_deployment" "ml_server" {
  # ... standard config

  spec {
    template {
      spec {
        container {
          # ... standard config

          resources {
            limits = {
              "nvidia.com/gpu" = 1  # Request 1 GPU
            }
          }
        }

        # Schedule on GPU nodes
        node_selector = {
          "nvidia.com/gpu" = "true"
        }

        toleration {
          key      = "nvidia.com/gpu"
          operator = "Exists"
          effect   = "NoSchedule"
        }
      }
    }
  }
}
```

---

## Storage Primitive → Kubernetes Storage

### Block Storage (PersistentVolume)

**Assumption**: StorageClasses are pre-configured in the cluster.

```hcl
# Abstract storage primitive
storage:
  name: "app-data"
  type: block
  size_gb: 128
  performance: premium

# Translates to:
resource "kubernetes_persistent_volume_claim" "app_data" {
  metadata {
    name      = "app-data"
    namespace = kubernetes_namespace.app.metadata[0].name
  }

  spec {
    access_modes = ["ReadWriteOnce"]

    resources {
      requests = {
        storage = "128Gi"
      }
    }

    storage_class_name = var.premium_storage_class  # e.g., "fast-ssd"
  }
}

# Mount in deployment
resource "kubernetes_deployment" "app_server" {
  # ... other config

  spec {
    template {
      spec {
        container {
          # ... container config

          volume_mount {
            name       = "app-data"
            mount_path = "/data"
          }
        }

        volume {
          name = "app-data"
          persistent_volume_claim {
            claim_name = kubernetes_persistent_volume_claim.app_data.metadata[0].name
          }
        }
      }
    }
  }
}
```

### Storage Class Mappings

```python
K8S_STORAGE_CLASS_MAPPING = {
    'standard': {
        'description': 'Standard HDD storage',
        'examples': ['standard', 'default']
    },
    'premium': {
        'description': 'Fast SSD storage',
        'examples': ['fast-ssd', 'premium', 'ssd']
    }
}
```

### Object Storage (via MinIO or S3-compatible)

For object storage, deploy MinIO operator or use external S3-compatible storage:

```hcl
# Option 1: Deploy MinIO using Helm
resource "helm_release" "minio" {
  name       = "minio"
  repository = "https://charts.min.io/"
  chart      = "minio"
  namespace  = kubernetes_namespace.app.metadata[0].name

  set {
    name  = "mode"
    value = "standalone"
  }

  set {
    name  = "persistence.size"
    value = "1000Gi"
  }

  set {
    name  = "resources.requests.memory"
    value = "2Gi"
  }
}

# Create bucket
resource "kubernetes_job" "create_bucket" {
  metadata {
    name      = "create-bucket"
    namespace = kubernetes_namespace.app.metadata[0].name
  }

  spec {
    template {
      metadata {}
      spec {
        container {
          name    = "mc"
          image   = "minio/mc:latest"
          command = ["/bin/sh", "-c"]
          args = [
            <<-EOT
            mc alias set minio http://minio:9000 $MINIO_ROOT_USER $MINIO_ROOT_PASSWORD
            mc mb minio/app-objects || true
            EOT
          ]

          env_from {
            secret_ref {
              name = "minio-secret"
            }
          }
        }
        restart_policy = "Never"
      }
    }
  }

  wait_for_completion = true
}
```

### File Storage (NFS or CephFS)

```hcl
# Abstract storage primitive
storage:
  name: "shared-files"
  type: file
  size_gb: 500

# Translates to (assuming NFS server exists):
resource "kubernetes_persistent_volume" "shared_files" {
  metadata {
    name = "shared-files"
  }

  spec {
    capacity = {
      storage = "500Gi"
    }

    access_modes = ["ReadWriteMany"]

    persistent_volume_source {
      nfs {
        server = var.nfs_server
        path   = "/exports/shared-files"
      }
    }
  }
}

resource "kubernetes_persistent_volume_claim" "shared_files" {
  metadata {
    name      = "shared-files"
    namespace = kubernetes_namespace.app.metadata[0].name
  }

  spec {
    access_modes = ["ReadWriteMany"]

    resources {
      requests = {
        storage = "500Gi"
      }
    }

    volume_name = kubernetes_persistent_volume.shared_files.metadata[0].name
  }
}
```

---

## Database Primitive → Kubernetes Database Operators

### PostgreSQL (CloudNativePG Operator)

**Assumption**: CloudNativePG operator is installed in cluster.

```hcl
# Abstract database primitive
database:
  name: "app-db"
  engine: postgres
  version: "15"
  size: medium
  storage_gb: 128
  high_availability: true

# Translates to:
resource "kubernetes_manifest" "app_db_cluster" {
  manifest = {
    apiVersion = "postgresql.cnpg.io/v1"
    kind       = "Cluster"

    metadata = {
      name      = "app-db"
      namespace = kubernetes_namespace.app.metadata[0].name
    }

    spec = {
      instances = 3  # High availability

      imageName = "ghcr.io/cloudnative-pg/postgresql:15"

      postgresql = {
        parameters = {
          max_connections = "200"
          shared_buffers  = "4GB"
        }
      }

      resources = {
        requests = {
          cpu    = "1000m"
          memory = "4Gi"
        }
        limits = {
          cpu    = "2000m"
          memory = "8Gi"
        }
      }

      storage = {
        size         = "128Gi"
        storageClass = var.premium_storage_class
      }

      backup = {
        retentionPolicy = "14d"
        barmanObjectStore = {
          destinationPath = "s3://backups/app-db"
          s3Credentials = {
            accessKeyId = {
              name = "backup-creds"
              key  = "ACCESS_KEY_ID"
            }
            secretAccessKey = {
              name = "backup-creds"
              key  = "SECRET_ACCESS_KEY"
            }
          }
          wal = {
            compression = "gzip"
          }
        }
      }
    }
  }
}

# Service is created automatically by operator
# Access via: app-db-rw.namespace.svc.cluster.local (read-write)
#             app-db-ro.namespace.svc.cluster.local (read-only)
```

### MySQL (MySQL Operator)

```yaml
# Using kubectl or kubernetes_manifest
apiVersion: mysql.oracle.com/v2
kind: InnoDBCluster
metadata:
  name: app-db
spec:
  secretName: app-db-credentials
  tlsUseSelfSigned: true
  instances: 3
  router:
    instances: 2
  datadirVolumeClaimTemplate:
    accessModes:
      - ReadWriteOnce
    resources:
      requests:
        storage: 128Gi
    storageClassName: premium
```

### Redis (Redis Operator)

```hcl
resource "helm_release" "redis" {
  name       = "app-cache"
  repository = "https://charts.bitnami.com/bitnami"
  chart      = "redis"
  namespace  = kubernetes_namespace.app.metadata[0].name

  set {
    name  = "architecture"
    value = "standalone"  # or "replication" for HA
  }

  set {
    name  = "master.persistence.size"
    value = "10Gi"
  }

  set {
    name  = "master.resources.requests.memory"
    value = "2Gi"
  }

  set {
    name  = "master.resources.requests.cpu"
    value = "500m"
  }
}
```

---

## Network Primitive → Kubernetes Networking

### Network (Namespace + NetworkPolicy)

```hcl
# Abstract network primitive
network:
  name: "main-network"
  cidr: "10.0.0.0/16"  # Ignored in K8s (cluster-level config)

# Translates to:
resource "kubernetes_namespace" "app" {
  metadata {
    name = "main-network"

    labels = {
      name    = "main-network"
      managed = "caas"
    }
  }
}

# Default deny all ingress
resource "kubernetes_network_policy" "default_deny" {
  metadata {
    name      = "default-deny-ingress"
    namespace = kubernetes_namespace.app.metadata[0].name
  }

  spec {
    pod_selector {}

    policy_types = ["Ingress"]
  }
}
```

### Firewall Rules (NetworkPolicies)

```hcl
# Abstract firewall rules
firewall_rules:
  - name: "allow-app-to-db"
    direction: inbound
    action: allow
    source: "app-subnet"
    destination: "db-subnet"
    port: "5432"
    protocol: tcp

# Translates to:
resource "kubernetes_network_policy" "allow_app_to_db" {
  metadata {
    name      = "allow-app-to-db"
    namespace = kubernetes_namespace.app.metadata[0].name
  }

  spec {
    pod_selector {
      match_labels = {
        component = "database"
      }
    }

    policy_types = ["Ingress"]

    ingress {
      from {
        pod_selector {
          match_labels = {
            app = "app-server"
          }
        }
      }

      ports {
        protocol = "TCP"
        port     = "5432"
      }
    }
  }
}
```

### Load Balancer (Ingress)

```hcl
# Abstract load balancer
load_balancer:
  enabled: true
  type: public
  ports:
    - frontend: 443
      backend: 8080
      protocol: https

# Translates to:
resource "kubernetes_ingress_v1" "app_ingress" {
  metadata {
    name      = "app-ingress"
    namespace = kubernetes_namespace.app.metadata[0].name

    annotations = {
      "cert-manager.io/cluster-issuer"         = "letsencrypt-prod"
      "nginx.ingress.kubernetes.io/ssl-redirect" = "true"
    }
  }

  spec {
    ingress_class_name = "nginx"

    tls {
      hosts       = [var.domain_name]
      secret_name = "app-tls-cert"
    }

    rule {
      host = var.domain_name

      http {
        path {
          path      = "/"
          path_type = "Prefix"

          backend {
            service {
              name = kubernetes_service.app_server.metadata[0].name
              port {
                number = 80
              }
            }
          }
        }
      }
    }
  }
}

# Certificate (using cert-manager)
resource "kubernetes_manifest" "app_certificate" {
  manifest = {
    apiVersion = "cert-manager.io/v1"
    kind       = "Certificate"

    metadata = {
      name      = "app-tls-cert"
      namespace = kubernetes_namespace.app.metadata[0].name
    }

    spec = {
      secretName = "app-tls-cert"
      issuerRef = {
        name = "letsencrypt-prod"
        kind = "ClusterIssuer"
      }
      dnsNames = [var.domain_name]
    }
  }
}
```

---

## Special Considerations

### Cluster Requirements

Before deploying, the K8s cluster must have:

| Component | Purpose | Installation |
|-----------|---------|--------------|
| **Ingress Controller** | HTTP(S) load balancing | NGINX, Traefik, HAProxy |
| **Cert Manager** | TLS certificate management | `kubectl apply -f cert-manager.yaml` |
| **CSI Driver** | Persistent volume provisioning | Cloud-specific or Ceph/Longhorn |
| **Metrics Server** | HPA autoscaling | `kubectl apply -f metrics-server.yaml` |
| **CloudNativePG** (optional) | PostgreSQL operator | `kubectl apply -f cnpg-operator.yaml` |
| **MinIO Operator** (optional) | Object storage | Helm chart |

### Resource Quotas

Set namespace-level quotas to prevent resource exhaustion:

```hcl
resource "kubernetes_resource_quota" "app_quota" {
  metadata {
    name      = "app-quota"
    namespace = kubernetes_namespace.app.metadata[0].name
  }

  spec {
    hard = {
      "requests.cpu"    = "20"      # 20 CPUs
      "requests.memory" = "64Gi"    # 64 GB RAM
      "requests.storage" = "500Gi"  # 500 GB storage
      "persistentvolumeclaims" = "10"
      "pods" = "50"
    }
  }
}
```

### Node Affinity and Tolerations

For workload placement control:

```hcl
# Prefer running on specific node pool
affinity {
  node_affinity {
    preferred_during_scheduling_ignored_during_execution {
      weight = 100
      preference {
        match_expressions {
          key      = "workload-type"
          operator = "In"
          values   = ["application"]
        }
      }
    }
  }
}

# Tolerate taints
toleration {
  key      = "dedicated"
  operator = "Equal"
  value    = "application"
  effect   = "NoSchedule"
}
```

### Service Mesh Integration

If using Istio/Linkerd:

```hcl
# Add sidecar injection annotation
resource "kubernetes_namespace" "app" {
  metadata {
    name = "main-network"

    labels = {
      "istio-injection" = "enabled"
      # or "linkerd.io/inject" = "enabled"
    }
  }
}
```

---

## Outputs

Kubernetes resource outputs:

```python
K8S_RESOURCE_OUTPUTS = {
    'compute': {
        'service_name': 'service.metadata.0.name',
        'service_ip': 'service.spec.0.cluster_ip',
        'endpoint': '<service-name>.<namespace>.svc.cluster.local'
    },
    'storage_block': {
        'pvc_name': 'pvc.metadata.0.name',
        'volume_name': 'pvc.spec.0.volume_name'
    },
    'database_postgres': {
        'connection_string': '<cluster-name>-rw.<namespace>.svc.cluster.local:5432',
        'read_only_endpoint': '<cluster-name>-ro.<namespace>.svc.cluster.local:5432'
    },
    'ingress': {
        'hostname': 'ingress.spec.0.rule.0.host',
        'url': 'https://<hostname>/'
    }
}
```

---

## Complete Example

Full translation of a capability to Kubernetes resources:

```yaml
# Input: Web Application capability
capability:
  primitives:
    network:
      - name: app-namespace

    compute:
      - name: app-server
        size: medium
        scaling:
          min_instances: 2
          max_instances: 10

    database:
      - name: app-db
        engine: postgres
        version: "15"
        size: medium
```

Generates Kubernetes manifests with:
- Namespace
- Deployment (2-10 replicas, 1 CPU/2Gi RAM each)
- Service (ClusterIP)
- HorizontalPodAutoscaler
- CloudNativePG Cluster (3 instances for HA)
- PersistentVolumeClaim
- NetworkPolicies
- Ingress (if public load balancer specified)

**Note**: Unlike cloud providers, cost depends on the underlying infrastructure (bare metal, managed K8s, etc.)

---

## Hybrid Deployment Strategy

For on-premises Kubernetes, consider:

1. **Dev/Test on K8s**: Low cost, fast iteration
2. **Production on Cloud**: Managed services, easier operations
3. **Hybrid**: Kubernetes for apps, cloud-managed databases

```yaml
deployment:
  environment: dev
  provider_preference:
    - kubernetes  # Try on-prem first
    - azure       # Fallback to cloud
```

---

## Next Steps

1. Create Terraform modules for K8s resources
2. Document required cluster operators and their installation
3. Build cluster capability checker (what operators are installed?)
4. Create Helm chart templates for common deployments
5. Integration with GitOps workflows (ArgoCD, Flux)
