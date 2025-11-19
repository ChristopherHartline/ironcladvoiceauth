# Primitive Schemas

This document defines the cloud-agnostic primitive schemas that form the building blocks for capabilities.

## Design Principles

1. **Abstraction over configuration** - Use meaningful tiers instead of provider-specific SKUs
2. **Sensible defaults** - Most attributes should have reasonable defaults
3. **Escape hatches** - Allow provider-specific overrides when needed
4. **Composition-friendly** - Primitives reference each other by name

---

## Compute Primitive

Represents a computational resource (VM, container, or serverless function).

### Schema

```yaml
compute:
  name: string                    # Unique identifier within capability
  type: vm | container | function # Compute model

  # Sizing (abstract tiers)
  size: micro | small | medium | large | xlarge | xxlarge

  # Performance characteristics
  burstable: boolean              # Default: false
  gpu:
    enabled: boolean              # Default: false
    type: standard | high-memory  # GPU tier if enabled

  # Operating environment
  os: linux | windows             # Required for VM type
  image: string                   # Base image/AMI (optional, uses defaults)

  # Configuration
  startup_script: string          # Cloud-init or equivalent
  environment:                    # Environment variables
    key: value

  # Relationships
  network: string                 # Reference to network primitive
  storage: [string]               # References to storage primitives

  # Scaling (optional)
  scaling:
    min_instances: integer        # Default: 1
    max_instances: integer        # Default: 1
    metric: cpu | memory | custom # Scale trigger
    threshold: integer            # Percentage threshold

  # Provider hints (optional)
  provider_hints:
    azure: {}                     # Azure-specific overrides
    gcp: {}                       # GCP-specific overrides
    kubernetes: {}                # K8s-specific overrides
```

### Size Mappings

| Abstract Size | vCPU | Memory | Azure           | GCP              | Kubernetes      |
|---------------|------|--------|-----------------|------------------|-----------------|
| micro         | 1    | 1 GB   | B1s             | e2-micro         | 100m/128Mi      |
| small         | 1    | 2 GB   | B1ms            | e2-small         | 250m/512Mi      |
| medium        | 2    | 4 GB   | B2s / D2s_v3    | e2-medium        | 500m/1Gi        |
| large         | 4    | 16 GB  | D4s_v3          | e2-standard-4    | 1000m/4Gi       |
| xlarge        | 8    | 32 GB  | D8s_v3          | e2-standard-8    | 2000m/8Gi       |
| xxlarge       | 16   | 64 GB  | D16s_v3         | e2-standard-16   | 4000m/16Gi      |

### Example

```yaml
compute:
  name: app-server
  type: vm
  size: medium
  burstable: true
  os: linux
  network: main-network
  storage:
    - app-data
  startup_script: |
    #!/bin/bash
    apt-get update
    apt-get install -y docker.io
```

---

## Storage Primitive

Represents persistent storage resources.

### Schema

```yaml
storage:
  name: string                    # Unique identifier within capability
  type: block | object | file     # Storage model

  # Capacity
  size_gb: integer                # Storage size in GB

  # Performance
  performance: standard | premium # I/O tier
  iops: integer                   # Optional: specific IOPS requirement

  # Durability
  redundancy: local | zone | region | geo

  # Security
  encryption:
    enabled: boolean              # Default: true
    key_source: platform | customer # Who manages keys

  # Access (for object storage)
  public_access: boolean          # Default: false

  # Lifecycle
  lifecycle:
    archive_after_days: integer   # Move to cold storage
    delete_after_days: integer    # Auto-delete

  # Provider hints
  provider_hints:
    azure: {}
    gcp: {}
    kubernetes: {}
```

### Type Mappings

| Type   | Use Case              | Azure                  | GCP                    | Kubernetes        |
|--------|-----------------------|------------------------|------------------------|-------------------|
| block  | VM disks              | Managed Disk           | Persistent Disk        | PersistentVolume  |
| object | Unstructured data     | Blob Storage           | Cloud Storage          | MinIO/S3-compat   |
| file   | Shared file systems   | Azure Files            | Filestore              | NFS PV            |

### Example

```yaml
storage:
  name: app-data
  type: block
  size_gb: 100
  performance: premium
  redundancy: zone
  encryption:
    enabled: true
    key_source: platform
```

---

## Database Primitive

Represents managed database services.

### Schema

```yaml
database:
  name: string                    # Unique identifier within capability
  engine: postgres | mysql | mssql | mongodb | redis

  # Version
  version: string                 # Engine version (e.g., "14" for postgres)

  # Sizing
  size: small | medium | large | xlarge
  storage_gb: integer             # Database storage

  # High Availability
  high_availability: boolean      # Default: false (adds standby replicas)
  read_replicas: integer          # Default: 0

  # Backup
  backup:
    enabled: boolean              # Default: true
    retention_days: integer       # Default: 7
    geo_redundant: boolean        # Default: false

  # Security
  encryption_at_rest: boolean     # Default: true
  ssl_required: boolean           # Default: true

  # Network
  network: string                 # Reference to network primitive
  public_access: boolean          # Default: false

  # Provider hints
  provider_hints:
    azure: {}
    gcp: {}
    kubernetes: {}                # Would use operators like CloudNativePG
```

### Engine Mappings

| Engine   | Azure                    | GCP                  | Kubernetes              |
|----------|--------------------------|----------------------|-------------------------|
| postgres | Azure Database for PG    | Cloud SQL PostgreSQL | CloudNativePG Operator  |
| mysql    | Azure Database for MySQL | Cloud SQL MySQL      | MySQL Operator          |
| mssql    | Azure SQL Database       | Cloud SQL SQL Server | N/A (Windows)           |
| mongodb  | Cosmos DB (Mongo API)    | MongoDB Atlas*       | MongoDB Operator        |
| redis    | Azure Cache for Redis    | Memorystore          | Redis Operator          |

*May require marketplace integration

### Size Mappings

| Abstract Size | vCores | Memory | Typical Use                    |
|---------------|--------|--------|--------------------------------|
| small         | 2      | 4 GB   | Development, light workloads   |
| medium        | 4      | 16 GB  | Production, moderate traffic   |
| large         | 8      | 32 GB  | High traffic applications      |
| xlarge        | 16+    | 64 GB+ | Enterprise, heavy analytics    |

### Example

```yaml
database:
  name: app-db
  engine: postgres
  version: "14"
  size: medium
  storage_gb: 50
  high_availability: true
  backup:
    enabled: true
    retention_days: 14
  network: main-network
  public_access: false
```

---

## Network Primitive

Represents virtual network infrastructure.

### Schema

```yaml
network:
  name: string                    # Unique identifier within capability

  # Address space
  cidr: string                    # e.g., "10.0.0.0/16"

  # Subnets
  subnets:
    - name: string
      cidr: string                # e.g., "10.0.1.0/24"
      type: public | private | database

  # DNS
  dns:
    custom_servers: [string]      # Optional custom DNS servers

  # Security rules (simplified)
  firewall_rules:
    - name: string
      direction: inbound | outbound
      priority: integer           # Lower = higher priority
      action: allow | deny
      source: string              # CIDR, "any", or "internet"
      destination: string         # CIDR, "any", or subnet name
      port: string                # Port or range (e.g., "443", "8000-8080")
      protocol: tcp | udp | icmp | any

  # Load balancing
  load_balancer:
    enabled: boolean
    type: public | internal
    ports:
      - frontend: integer
        backend: integer
        protocol: tcp | http | https

  # Connectivity
  peering:
    - target: string              # Another network name or external ID

  # Provider hints
  provider_hints:
    azure: {}
    gcp: {}
    kubernetes: {}
```

### Type Mappings

| Component      | Azure                  | GCP                    | Kubernetes           |
|----------------|------------------------|------------------------|----------------------|
| Network        | Virtual Network        | VPC Network            | NetworkPolicy scope  |
| Subnet         | Subnet                 | Subnetwork             | Namespace isolation  |
| Firewall       | NSG                    | Firewall Rules         | NetworkPolicy        |
| Load Balancer  | Azure Load Balancer    | Cloud Load Balancing   | Service (LB type)    |

### Example

```yaml
network:
  name: main-network
  cidr: "10.0.0.0/16"

  subnets:
    - name: app-subnet
      cidr: "10.0.1.0/24"
      type: private
    - name: db-subnet
      cidr: "10.0.2.0/24"
      type: database

  firewall_rules:
    - name: allow-https
      direction: inbound
      priority: 100
      action: allow
      source: internet
      destination: app-subnet
      port: "443"
      protocol: tcp

    - name: allow-app-to-db
      direction: inbound
      priority: 200
      action: allow
      source: app-subnet
      destination: db-subnet
      port: "5432"
      protocol: tcp

  load_balancer:
    enabled: true
    type: public
    ports:
      - frontend: 443
        backend: 8080
        protocol: https
```

---

## Cross-Primitive References

Primitives reference each other by name within a capability:

```yaml
capability:
  name: web-application

  primitives:
    network:
      name: main-network
      # ... network config

    storage:
      name: app-data
      # ... storage config

    database:
      name: app-db
      network: main-network      # References network by name
      # ... database config

    compute:
      name: app-server
      network: main-network      # References network by name
      storage:
        - app-data              # References storage by name
      # ... compute config
```

---

## Provider-Specific Overrides

When abstraction isn't sufficient, use provider hints:

```yaml
compute:
  name: special-workload
  size: large

  provider_hints:
    azure:
      vm_size: Standard_L8s_v2    # Override to storage-optimized
      availability_zone: "1"
    gcp:
      machine_type: n2-highmem-8  # Override to high-memory
      preemptible: true
```

**Design note**: Provider hints should be the exception, not the rule. If hints are needed frequently, consider whether the abstraction needs refinement.

---

## Open Questions

1. **Tagging/Labels**: Should we have a standard tagging schema across all primitives?
2. **Secrets**: How do primitives reference secrets (DB passwords, API keys)?
3. **Outputs**: What values do primitives expose for cross-referencing (IPs, connection strings)?
4. **Validation**: Should schemas enforce provider capability constraints at definition time?
