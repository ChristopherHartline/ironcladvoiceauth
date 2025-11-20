# Common Cloud Resource Patterns & Bundles

Research findings on real-world cloud usage patterns and recommendations for CaaS resource bundles.

## Research Summary (2024-2025)

### Workload Distribution
- **51%** of enterprise workloads now in public cloud
- **D-series (Azure)** and **E2 (GCP)** are most popular for production
- Right-sizing can reduce costs by **45%**
- **83%** of CIOs considering workload repatriation (cost concerns)

### Most Common VM Categories

| Category | Azure Series | GCP Series | Typical Use |
|----------|--------------|------------|-------------|
| General Purpose | D-series (Dsv5, Dasv7) | E2, N2 | Web apps, APIs, microservices |
| Memory-Optimized | E-series (Easv5) | N2D | Databases, caching, in-memory analytics |
| Compute-Optimized | F-series (Fsv2) | C2, C4 | Batch processing, CI/CD, encoding |
| Burstable/Dev | B-series | E2-micro/small | Dev/test, low-traffic apps |

### Key Insights

1. **Avoid extremes**: Don't offer T2.micro equivalents (too small) or A100 GPUs (policy restricted)
2. **Regional availability**: B-series and specific SKUs aren't always available in all regions
3. **Sweet spot sizing**: 2-8 vCPUs with 8-32GB RAM covers most production workloads
4. **Auto-scaling matters**: 45% cost reduction potential
5. **Storage patterns**: ~40% of cloud budget goes to storage

---

## Recommended Resource Bundles

### Bundle 1: Web Application (Standard)
**Target**: Most common use case - web apps, REST APIs, small services

```yaml
capability:
  name: web-app-standard
  category: "Web & Application Servers"

  primitives:
    compute:
      - type: vm
        size: medium              # 4 vCPU, 16GB RAM
        burstable: false
        scaling:
          min_instances: 2        # HA
          max_instances: 10
          metric: cpu
          threshold: 70

    storage:
      - type: block
        size_gb: 128
        performance: standard
        redundancy: zone

    network:
      - cidr: "10.0.0.0/16"
        load_balancer:
          enabled: true
          type: public
          ports:
            - frontend: 443
              backend: 8080
        firewall_rules:
          - name: allow-https
            port: "443"
            source: internet

    database:
      - engine: postgres
        version: "15"
        size: medium              # 4 vCPU, 16GB RAM
        storage_gb: 100
        high_availability: true
        backup:
          retention_days: 7

# Mapping to cloud providers
mapping:
  azure:
    compute: "Standard_D4s_v5"    # 4 vCPU, 16GB, $140/mo
    database: "GP_Gen5_4"         # General Purpose 4 vCore
  gcp:
    compute: "n2-standard-4"      # 4 vCPU, 16GB, $122/mo
    database: "db-n1-standard-4"
  kubernetes:
    compute: "4000m CPU, 16Gi RAM"
    database: "CloudNativePG operator, 4 CPU, 16Gi"
```

**Monthly Cost Estimate**: $350-500 (including all resources)

---

### Bundle 2: Development Environment
**Target**: Dev/test, staging, personal sandboxes

```yaml
capability:
  name: dev-environment
  category: "Development & Testing"

  primitives:
    compute:
      - type: vm
        size: small               # 2 vCPU, 4GB RAM
        burstable: true           # Cost savings
        scaling:
          min_instances: 1
          max_instances: 2

    storage:
      - type: block
        size_gb: 50
        performance: standard
        redundancy: local         # Lower cost

    network:
      - cidr: "10.1.0.0/16"
        load_balancer:
          enabled: false          # Direct access
        firewall_rules:
          - name: allow-dev-access
            port: "22,80,443,8080"
            source: "10.0.0.0/8"  # Corp network only

    database:
      - engine: postgres
        version: "15"
        size: small               # 2 vCPU, 8GB RAM
        storage_gb: 32
        high_availability: false  # Not needed for dev
        backup:
          retention_days: 3

mapping:
  azure:
    compute: "Standard_B2s"       # Burstable, 2 vCPU, 4GB, $30/mo
    database: "B_Gen5_2"          # Basic tier
  gcp:
    compute: "e2-medium"          # 2 vCPU, 4GB, $24/mo
    database: "db-g1-small"
  kubernetes:
    compute: "1000m CPU, 4Gi RAM"
    database: "CloudNativePG, 1 CPU, 4Gi"
```

**Monthly Cost Estimate**: $75-125

---

### Bundle 3: Data Processing / Analytics
**Target**: ETL jobs, data pipelines, analytics workloads

```yaml
capability:
  name: data-processing
  category: "Data & Analytics"

  primitives:
    compute:
      - type: vm
        size: large               # 8 vCPU, 32GB RAM (memory-optimized)
        burstable: false
        scaling:
          min_instances: 1
          max_instances: 5
          metric: memory
          threshold: 80

    storage:
      - type: object              # For raw data
        size_gb: 1000
        performance: standard
        lifecycle:
          archive_after_days: 90

      - type: block               # For processing
        size_gb: 500
        performance: premium
        redundancy: zone

    network:
      - cidr: "10.2.0.0/16"
        load_balancer:
          enabled: false
        firewall_rules:
          - name: internal-only
            source: "10.0.0.0/8"

    database:
      - engine: postgres
        version: "15"
        size: large               # 8 vCPU, 32GB RAM
        storage_gb: 500
        high_availability: true
        read_replicas: 1
        backup:
          retention_days: 14
          geo_redundant: true

mapping:
  azure:
    compute: "Standard_E8s_v5"    # Memory-optimized, 8 vCPU, 64GB, $380/mo
    storage_object: "Standard_LRS Blob"
    database: "GP_Gen5_8"
  gcp:
    compute: "n2-highmem-8"       # 8 vCPU, 64GB, $380/mo
    storage_object: "Standard Storage"
    database: "db-n1-highmem-8"
  kubernetes:
    compute: "8000m CPU, 32Gi RAM"
    storage_object: "MinIO / S3-compatible"
    database: "CloudNativePG, 8 CPU, 32Gi"
```

**Monthly Cost Estimate**: $900-1200

---

### Bundle 4: Batch Processing / CI/CD
**Target**: Build systems, video encoding, scientific computing

```yaml
capability:
  name: batch-processing
  category: "Compute Intensive"

  primitives:
    compute:
      - type: vm
        size: xlarge              # 16 vCPU, 32GB RAM (compute-optimized)
        burstable: false
        scaling:
          min_instances: 0        # Scale to zero when idle
          max_instances: 10
          metric: cpu
          threshold: 70

    storage:
      - type: object              # For job artifacts
        size_gb: 500
        performance: standard
        lifecycle:
          delete_after_days: 30

      - type: block               # Scratch space
        size_gb: 200
        performance: premium

    network:
      - cidr: "10.3.0.0/16"
        load_balancer:
          enabled: false
        firewall_rules:
          - name: outbound-only
            direction: outbound
            destination: internet

    database:
      - engine: redis             # For job queues
        version: "7"
        size: small
        storage_gb: 10
        high_availability: false

mapping:
  azure:
    compute: "Standard_F16s_v2"   # Compute-optimized, 16 vCPU, 32GB, $340/mo
    database: "C1 Cache"
  gcp:
    compute: "c2-standard-16"     # 16 vCPU, 64GB, $560/mo
    database: "M1 Memorystore"
  kubernetes:
    compute: "16000m CPU, 32Gi RAM"
    database: "Redis Operator, 1 CPU, 2Gi"
```

**Monthly Cost Estimate**: $400-700 (when running; can scale to $0)

---

### Bundle 5: Microservices Platform
**Target**: Container-based apps, Kubernetes workloads, auto-scaling services

```yaml
capability:
  name: microservices-platform
  category: "Container & Orchestration"

  primitives:
    compute:
      - type: container           # Not VM
        size: medium              # Per-service sizing
        scaling:
          min_instances: 3        # Across services
          max_instances: 20
          metric: cpu
          threshold: 60

    storage:
      - type: object              # For assets
        size_gb: 100
        performance: standard

      - type: block               # Persistent volumes
        size_gb: 200
        performance: premium
        redundancy: zone

    network:
      - cidr: "10.4.0.0/16"
        load_balancer:
          enabled: true
          type: public
          ports:
            - frontend: 443
              backend: 8080
        firewall_rules:
          - name: allow-https
            port: "443"
            source: internet
          - name: inter-service
            port: "1-65535"
            source: "10.4.0.0/16"

    database:
      - engine: postgres
        version: "15"
        size: medium
        storage_gb: 100
        high_availability: true

      - engine: redis             # For caching
        version: "7"
        size: small
        storage_gb: 20

mapping:
  azure:
    compute: "AKS Standard_D2s_v5 nodes (3x)"
    database: "Flexible Server GP_Gen5_4"
  gcp:
    compute: "GKE n2-standard-2 nodes (3x)"
    database: "Cloud SQL db-n1-standard-4"
  kubernetes:
    compute: "Native K8s, 6000m CPU total, 24Gi RAM"
    database: "CloudNativePG + Redis operators"
```

**Monthly Cost Estimate**: $450-650

---

### Bundle 6: Enterprise Application
**Target**: ERP, CRM, business-critical apps with high availability

```yaml
capability:
  name: enterprise-application
  category: "Enterprise & Mission Critical"

  primitives:
    compute:
      - type: vm
        size: xlarge              # 8 vCPU, 32GB RAM
        burstable: false
        scaling:
          min_instances: 3        # Multi-AZ
          max_instances: 10
          metric: cpu
          threshold: 65

    storage:
      - type: block
        size_gb: 500
        performance: premium
        redundancy: geo           # Geographic redundancy

      - type: object
        size_gb: 2000
        performance: standard
        redundancy: geo

    network:
      - cidr: "10.5.0.0/16"
        load_balancer:
          enabled: true
          type: public
          ports:
            - frontend: 443
              backend: 8443
        firewall_rules:
          - name: allow-https
            port: "443"
            source: internet
          - name: allow-vpn
            port: "443,8443"
            source: "192.168.0.0/16"

    database:
      - engine: mssql             # Or postgres
        version: "2022"           # Or "15"
        size: xlarge              # 16 vCPU, 64GB RAM
        storage_gb: 1000
        high_availability: true
        read_replicas: 2
        backup:
          retention_days: 30
          geo_redundant: true

mapping:
  azure:
    compute: "Standard_D8s_v5"    # 8 vCPU, 32GB, $280/mo
    database: "BC_Gen5_16"        # Business Critical
  gcp:
    compute: "n2-standard-8"      # 8 vCPU, 32GB, $245/mo
    database: "db-n1-highmem-16"
  kubernetes:
    compute: "8000m CPU, 32Gi RAM per pod"
    database: "External managed DB recommended"
```

**Monthly Cost Estimate**: $1500-2500

---

## Summary Comparison

| Bundle | vCPU Range | RAM Range | Use Case | Monthly Cost | Priority |
|--------|------------|-----------|----------|--------------|----------|
| Web App | 4-8 | 16-32GB | Most common | $350-500 | **HIGH** |
| Dev/Test | 2 | 4-8GB | Development | $75-125 | **HIGH** |
| Data Processing | 8-16 | 32-64GB | Analytics | $900-1200 | **MEDIUM** |
| Batch/CI | 16 | 32GB | Compute jobs | $400-700* | **MEDIUM** |
| Microservices | 6-12 | 24-48GB | Containers | $450-650 | **HIGH** |
| Enterprise | 8-16 | 32-64GB | Mission critical | $1500-2500 | **LOW** |

*Can scale to $0 when idle

---

## Implementation Recommendations

### Phase 1: Essential Bundles
Start with these three bundles that cover 80% of use cases:
1. **Web Application (Standard)** - Most common workload
2. **Development Environment** - Every team needs this
3. **Microservices Platform** - Modern architecture pattern

### Phase 2: Specialized Bundles
Add these based on demand:
4. **Data Processing** - For data teams
5. **Batch Processing** - For CI/CD and compute jobs

### Phase 3: Enterprise Bundles
6. **Enterprise Application** - For high-value, mission-critical apps

---

## Regional Availability Concerns

Based on research, we need to check availability for:

### Azure
- **B-series** (burstable): Not available in all regions
- **Spot instances**: Variable availability
- **GPU SKUs**: Limited regions
- **Specific zones**: May lack capacity

### GCP
- **E2 shared-core**: Limited in some regions
- **C2/C4**: Newer series, selective availability
- **A2 (GPU)**: Very limited regions
- **Preemptible**: Subject to availability

### Key Questions for Availability Tool
1. Is SKU available in target region?
2. Are there capacity constraints (quotas)?
3. What's the fallback SKU if preferred is unavailable?
4. Can we reserve capacity for critical workloads?

---

## Next Steps

1. **Build availability query tools** - Check real-time SKU availability
2. **Define fallback mappings** - If D4s_v5 unavailable, use D4s_v4
3. **Create cost estimator** - Real-time pricing data
4. **Regional constraints** - Policy engine for allowed regions
