# GCP Provider Adapter

Complete mapping specification for translating abstract CaaS primitives to GCP resources.

## Overview

The GCP adapter translates abstract primitives into Google Cloud resources using the Terraform `google` provider.

**Provider**: `hashicorp/google` v5.x+
**Authentication**: Service account or workload identity federation
**Primary Regions**: us-east1, us-central1, us-west1, europe-west1, europe-west4

---

## Compute Primitive → GCP Compute Engine

### Size Mappings

| Abstract Size | Standard Machine | Spot/Preemptible | vCPU | Memory | Monthly Cost* | Spot Cost* |
|---------------|------------------|------------------|------|--------|---------------|------------|
| micro | e2-micro | e2-micro | 2 | 1 GB | $7 | $2 |
| small | e2-medium | e2-medium | 2 | 4 GB | $24 | $7 |
| medium | n2-standard-4 | n2-standard-4 | 4 | 16 GB | $122 | $37 |
| large | n2-standard-8 | n2-standard-8 | 8 | 32 GB | $245 | $74 |
| xlarge | n2-standard-16 | n2-standard-16 | 16 | 64 GB | $489 | $147 |
| xxlarge | n2-standard-32 | n2-standard-32 | 32 | 128 GB | $978 | $293 |

*Approximate us-central1 pricing (Linux)

### Burstable Mappings

For burstable workloads, use E2 shared-core or standard instances:

| Abstract Size | Burstable Machine | vCPU | Memory | Monthly Cost* |
|---------------|-------------------|------|--------|---------------|
| small | e2-small | 2 | 2 GB | $16 |
| medium | e2-medium | 2 | 4 GB | $24 |

### GPU Mappings

| Abstract Tier | Machine Type | GPU Type | GPU Count | GPU Memory | Use Case |
|---------------|--------------|----------|-----------|------------|----------|
| standard | n1-standard-4 + T4 | NVIDIA T4 | 1 | 16 GB | ML inference |
| high-memory | n1-standard-8 + V100 | NVIDIA V100 | 1 | 16 GB | ML training |
| inference | n1-standard-2 + T4 | NVIDIA T4 | 1 | 16 GB | Low-latency inference |

### OS Image Mappings

```python
GCP_OS_IMAGES = {
    'linux': {
        'ubuntu-22.04': {
            'project': 'ubuntu-os-cloud',
            'family': 'ubuntu-2204-lts'
        },
        'ubuntu-20.04': {
            'project': 'ubuntu-os-cloud',
            'family': 'ubuntu-2004-lts'
        },
        'debian-11': {
            'project': 'debian-cloud',
            'family': 'debian-11'
        },
        'rhel-9': {
            'project': 'rhel-cloud',
            'family': 'rhel-9'
        },
        'cos': {  # Container-Optimized OS
            'project': 'cos-cloud',
            'family': 'cos-stable'
        }
    },
    'windows': {
        'server-2022': {
            'project': 'windows-cloud',
            'family': 'windows-2022'
        },
        'server-2019': {
            'project': 'windows-cloud',
            'family': 'windows-2019'
        }
    }
}
```

### Terraform Resource Mapping

```hcl
# Abstract compute primitive
compute:
  name: "app-server"
  size: medium
  os: linux
  burstable: false

# Translates to:
resource "google_compute_instance" "app_server" {
  name         = "app-server"
  machine_type = "n2-standard-4"
  zone         = "us-central1-a"

  boot_disk {
    initialize_params {
      image = "ubuntu-os-cloud/ubuntu-2204-lts"
      size  = 20  # GB
      type  = "pd-balanced"
    }
  }

  network_interface {
    network    = google_compute_network.main_network.id
    subnetwork = google_compute_subnetwork.app_subnet.id

    # No external IP by default (private)
    # access_config {} # Uncomment for public IP
  }

  metadata = {
    ssh-keys = "adminuser:${var.ssh_public_key}"
  }

  metadata_startup_script = var.startup_script

  tags = ["app-server", "web"]

  service_account {
    email  = google_service_account.compute_sa.email
    scopes = ["cloud-platform"]
  }
}

resource "google_service_account" "compute_sa" {
  account_id   = "app-server-sa"
  display_name = "Service Account for app-server"
}
```

### Instance Groups (for Scaling)

```hcl
# Abstract compute with scaling
compute:
  name: "app-server"
  size: medium
  scaling:
    min_instances: 2
    max_instances: 10
    metric: cpu
    threshold: 70

# Translates to:
resource "google_compute_instance_template" "app_server_template" {
  name_prefix  = "app-server-"
  machine_type = "n2-standard-4"
  region       = "us-central1"

  disk {
    source_image = "ubuntu-os-cloud/ubuntu-2204-lts"
    auto_delete  = true
    boot         = true
    disk_size_gb = 20
    disk_type    = "pd-balanced"
  }

  network_interface {
    network    = google_compute_network.main_network.id
    subnetwork = google_compute_subnetwork.app_subnet.id
  }

  metadata = {
    ssh-keys = "adminuser:${var.ssh_public_key}"
  }

  metadata_startup_script = var.startup_script

  lifecycle {
    create_before_destroy = true
  }
}

resource "google_compute_region_instance_group_manager" "app_server_igm" {
  name   = "app-server-igm"
  region = "us-central1"

  base_instance_name = "app-server"
  target_size        = 2

  version {
    instance_template = google_compute_instance_template.app_server_template.id
  }

  named_port {
    name = "http"
    port = 8080
  }

  auto_healing_policies {
    health_check      = google_compute_health_check.app_server_hc.id
    initial_delay_sec = 300
  }
}

resource "google_compute_region_autoscaler" "app_server_autoscaler" {
  name   = "app-server-autoscaler"
  region = "us-central1"
  target = google_compute_region_instance_group_manager.app_server_igm.id

  autoscaling_policy {
    max_replicas    = 10
    min_replicas    = 2
    cooldown_period = 60

    cpu_utilization {
      target = 0.7
    }
  }
}

resource "google_compute_health_check" "app_server_hc" {
  name = "app-server-health-check"

  http_health_check {
    port         = 8080
    request_path = "/health"
  }

  check_interval_sec  = 10
  timeout_sec         = 5
  healthy_threshold   = 2
  unhealthy_threshold = 3
}
```

---

## Storage Primitive → GCP Storage

### Block Storage (Persistent Disks)

| Abstract Config | Disk Type | IOPS | Throughput | Cost/GB/mo* |
|-----------------|-----------|------|------------|-------------|
| standard + local | pd-standard | 0.75/GB | 12 MB/s | $0.04 |
| standard + zone | pd-balanced | 6/GB | 28 MB/s | $0.10 |
| premium + zone | pd-ssd | 30/GB | 48 MB/s | $0.17 |
| premium + region | pd-ssd (regional) | 30/GB | 48 MB/s | $0.34 |

*Approximate pricing

```hcl
# Abstract storage primitive
storage:
  name: "app-data"
  type: block
  size_gb: 128
  performance: premium
  redundancy: zone

# Translates to:
resource "google_compute_disk" "app_data" {
  name  = "app-data"
  type  = "pd-ssd"
  zone  = "us-central1-a"
  size  = 128

  labels = {
    managed-by = "caas"
  }
}

# Attachment to instance
resource "google_compute_attached_disk" "app_data_attach" {
  disk     = google_compute_disk.app_data.id
  instance = google_compute_instance.app_server.id
}
```

### Object Storage (Cloud Storage)

| Abstract Config | Storage Class | Replication | Cost/GB/mo* |
|-----------------|---------------|-------------|-------------|
| standard + local | Standard | Single region | $0.020 |
| standard + region | Standard | Dual region | $0.026 |
| standard + geo | Standard | Multi-region | $0.026 |

```hcl
# Abstract storage primitive
storage:
  name: "app-objects"
  type: object
  size_gb: 1000
  performance: standard
  redundancy: region
  public_access: false

# Translates to:
resource "google_storage_bucket" "app_objects" {
  name          = "app-objects-${var.project_id}"
  location      = "US"  # Multi-region
  storage_class = "STANDARD"

  uniform_bucket_level_access = true

  versioning {
    enabled = true
  }

  lifecycle_rule {
    condition {
      age = 90
    }
    action {
      type          = "SetStorageClass"
      storage_class = "NEARLINE"
    }
  }

  lifecycle_rule {
    condition {
      age = 365
    }
    action {
      type          = "SetStorageClass"
      storage_class = "COLDLINE"
    }
  }
}

resource "google_storage_bucket_iam_member" "app_objects_private" {
  bucket = google_storage_bucket.app_objects.name
  role   = "roles/storage.objectViewer"
  member = "serviceAccount:${google_service_account.compute_sa.email}"
}
```

### File Storage (Filestore)

```hcl
# Abstract storage primitive
storage:
  name: "shared-files"
  type: file
  size_gb: 1024  # Minimum 1TB
  performance: premium

# Translates to:
resource "google_filestore_instance" "shared_files" {
  name = "shared-files"
  zone = "us-central1-a"
  tier = "PREMIUM"

  file_shares {
    capacity_gb = 1024
    name        = "data"
  }

  networks {
    network = google_compute_network.main_network.name
    modes   = ["MODE_IPV4"]
  }
}
```

---

## Database Primitive → GCP Database Services

### Cloud SQL (PostgreSQL)

| Abstract Size | Machine Type | vCPU | Memory | Cost/mo* |
|---------------|--------------|------|--------|----------|
| small | db-custom-2-8192 | 2 | 8 GB | $100 |
| medium | db-custom-4-16384 | 4 | 16 GB | $200 |
| large | db-custom-8-32768 | 8 | 32 GB | $400 |
| xlarge | db-custom-16-65536 | 16 | 64 GB | $800 |

*Approximate pricing (PostgreSQL)

```hcl
# Abstract database primitive
database:
  name: "app-db"
  engine: postgres
  version: "15"
  size: medium
  storage_gb: 128
  high_availability: true
  backup:
    retention_days: 14

# Translates to:
resource "google_sql_database_instance" "app_db" {
  name             = "app-db"
  database_version = "POSTGRES_15"
  region           = "us-central1"

  settings {
    tier              = "db-custom-4-16384"
    disk_size         = 128
    disk_type         = "PD_SSD"
    disk_autoresize   = true
    availability_type = "REGIONAL"  # High availability

    backup_configuration {
      enabled                        = true
      point_in_time_recovery_enabled = true
      start_time                     = "02:00"
      transaction_log_retention_days = 7
      backup_retention_settings {
        retained_backups = 14
      }
    }

    ip_configuration {
      ipv4_enabled    = false
      private_network = google_compute_network.main_network.id
    }

    maintenance_window {
      day  = 7  # Sunday
      hour = 2
    }
  }

  deletion_protection = true
}

resource "google_sql_database" "app_database" {
  name     = "application"
  instance = google_sql_database_instance.app_db.name
}

resource "google_sql_user" "app_db_user" {
  name     = "app_user"
  instance = google_sql_database_instance.app_db.name
  password = var.database_password
}
```

### Cloud SQL (MySQL)

```python
GCP_MYSQL_MAPPING = {
    'resource_type': 'google_sql_database_instance',
    'versions': ['MYSQL_5_7', 'MYSQL_8_0'],
    'sizes': {
        'small': 'db-custom-2-8192',
        'medium': 'db-custom-4-16384',
        'large': 'db-custom-8-32768',
        'xlarge': 'db-custom-16-65536'
    }
}
```

### Cloud SQL (SQL Server)

```python
GCP_MSSQL_MAPPING = {
    'resource_type': 'google_sql_database_instance',
    'versions': ['SQLSERVER_2019_STANDARD', 'SQLSERVER_2019_ENTERPRISE'],
    'sizes': {
        'small': 'db-custom-2-8192',
        'medium': 'db-custom-4-16384',
        'large': 'db-custom-8-32768',
        'xlarge': 'db-custom-16-65536'
    }
}
```

### Memorystore (Redis)

```hcl
# Abstract database primitive
database:
  name: "app-cache"
  engine: redis
  version: "7"
  size: small

# Translates to:
resource "google_redis_instance" "app_cache" {
  name           = "app-cache"
  memory_size_gb = 5

  region         = "us-central1"
  tier           = "STANDARD_HA"
  redis_version  = "REDIS_7_0"

  authorized_network = google_compute_network.main_network.id

  maintenance_policy {
    weekly_maintenance_window {
      day = "SUNDAY"
      start_time {
        hours   = 2
        minutes = 0
      }
    }
  }
}
```

---

## Network Primitive → GCP Networking

### VPC Network

```hcl
# Abstract network primitive
network:
  name: "main-network"
  cidr: "10.0.0.0/16"
  subnets:
    - name: "app-subnet"
      cidr: "10.0.1.0/24"
      type: private
    - name: "db-subnet"
      cidr: "10.0.2.0/24"
      type: database

# Translates to:
resource "google_compute_network" "main_network" {
  name                    = "main-network"
  auto_create_subnetworks = false
}

resource "google_compute_subnetwork" "app_subnet" {
  name          = "app-subnet"
  ip_cidr_range = "10.0.1.0/24"
  region        = "us-central1"
  network       = google_compute_network.main_network.id

  private_ip_google_access = true
}

resource "google_compute_subnetwork" "db_subnet" {
  name          = "db-subnet"
  ip_cidr_range = "10.0.2.0/24"
  region        = "us-central1"
  network       = google_compute_network.main_network.id

  private_ip_google_access = true
}

# Private Service Connection for Cloud SQL
resource "google_compute_global_address" "private_ip_range" {
  name          = "private-ip-range"
  purpose       = "VPC_PEERING"
  address_type  = "INTERNAL"
  prefix_length = 16
  network       = google_compute_network.main_network.id
}

resource "google_service_networking_connection" "private_vpc_connection" {
  network                 = google_compute_network.main_network.id
  service                 = "servicenetworking.googleapis.com"
  reserved_peering_ranges = [google_compute_global_address.private_ip_range.name]
}
```

### Firewall Rules

```hcl
# Abstract firewall rules
firewall_rules:
  - name: "allow-https"
    direction: inbound
    priority: 100
    action: allow
    source: "internet"
    destination: "app-subnet"
    port: "443"
    protocol: tcp

# Translates to:
resource "google_compute_firewall" "allow_https" {
  name    = "allow-https"
  network = google_compute_network.main_network.name

  allow {
    protocol = "tcp"
    ports    = ["443"]
  }

  source_ranges = ["0.0.0.0/0"]  # Internet
  target_tags   = ["web-server"]

  priority = 100
}

# Internal firewall rule
resource "google_compute_firewall" "allow_internal" {
  name    = "allow-internal"
  network = google_compute_network.main_network.name

  allow {
    protocol = "tcp"
    ports    = ["0-65535"]
  }

  allow {
    protocol = "udp"
    ports    = ["0-65535"]
  }

  allow {
    protocol = "icmp"
  }

  source_ranges = ["10.0.0.0/16"]
}
```

### Load Balancer

```hcl
# Abstract load balancer
load_balancer:
  enabled: true
  type: public
  ports:
    - frontend: 443
      backend: 8080
      protocol: https

# Translates to (HTTP(S) Load Balancer):
resource "google_compute_global_address" "lb_ip" {
  name = "lb-ip"
}

resource "google_compute_global_forwarding_rule" "https" {
  name       = "https-forwarding-rule"
  target     = google_compute_target_https_proxy.default.id
  port_range = "443"
  ip_address = google_compute_global_address.lb_ip.address
}

resource "google_compute_target_https_proxy" "default" {
  name             = "https-proxy"
  url_map          = google_compute_url_map.default.id
  ssl_certificates = [google_compute_managed_ssl_certificate.default.id]
}

resource "google_compute_managed_ssl_certificate" "default" {
  name = "managed-cert"

  managed {
    domains = [var.domain_name]
  }
}

resource "google_compute_url_map" "default" {
  name            = "url-map"
  default_service = google_compute_backend_service.default.id
}

resource "google_compute_backend_service" "default" {
  name          = "backend-service"
  protocol      = "HTTP"
  port_name     = "http"
  timeout_sec   = 30

  backend {
    group           = google_compute_region_instance_group_manager.app_server_igm.instance_group
    balancing_mode  = "UTILIZATION"
    capacity_scaler = 1.0
  }

  health_checks = [google_compute_health_check.app_server_hc.id]
}
```

---

## Special Considerations

### Regional Availability

Machine type availability by region:

```python
GCP_REGIONAL_RESTRICTIONS = {
    'e2-micro': ['all'],  # Available in all regions
    'n2-standard-4': ['all'],
    'a2-highgpu-1g': [  # A100 GPUs limited
        'us-central1', 'europe-west4', 'asia-southeast1'
    ],
    'c2-standard-60': [  # Large compute-optimized
        'us-central1', 'us-east1', 'europe-west1', 'asia-east1'
    ]
}
```

### Quotas and Limits

| Resource Type | Default Limit | Request Increase |
|---------------|---------------|------------------|
| CPUs per region | 24 | Via Quotas page |
| Persistent Disk (SSD) | 500 GB | Via Quotas page |
| In-use IP addresses | 8 | Via Quotas page |
| Cloud Storage buckets | 1000 | Automatic |

### Naming Conventions

GCP resource naming restrictions:

```python
GCP_NAMING_RULES = {
    'instance': {
        'max_length': 63,
        'pattern': r'^[a-z]([-a-z0-9]*[a-z0-9])?$',
        'description': 'Lowercase letters, numbers, hyphens'
    },
    'storage_bucket': {
        'max_length': 63,
        'pattern': r'^[a-z0-9][a-z0-9-_.]*[a-z0-9]$',
        'globally_unique': True
    },
    'sql_instance': {
        'max_length': 98,
        'pattern': r'^[a-z]([-a-z0-9]*[a-z0-9])?$',
        'globally_unique': True
    },
    'network': {
        'max_length': 63,
        'pattern': r'^[a-z]([-a-z0-9]*[a-z0-9])?$'
    }
}
```

### Cost Optimization

```python
GCP_COST_OPTIMIZATIONS = {
    'committed_use_discounts': {
        '1_year': 0.37,  # 37% discount
        '3_year': 0.55   # 55% discount
    },
    'sustained_use_discounts': {
        'automatic': True,
        'max_discount': 0.30  # Up to 30% for sustained use
    },
    'preemptible_instances': {
        'discount': 0.80,  # Up to 80% discount
        'max_runtime': 24,  # hours
        'eviction_notice': 30  # seconds
    },
    'spot_instances': {
        'discount': 0.91,  # Up to 91% discount
        'no_max_runtime': True
    }
}
```

### Service Account Best Practices

```hcl
# Create minimal-privilege service account for compute
resource "google_service_account" "app_sa" {
  account_id   = "app-server"
  display_name = "Application Server Service Account"
}

# Grant only necessary roles
resource "google_project_iam_member" "app_sa_storage" {
  project = var.project_id
  role    = "roles/storage.objectViewer"
  member  = "serviceAccount:${google_service_account.app_sa.email}"
}

resource "google_project_iam_member" "app_sa_sql" {
  project = var.project_id
  role    = "roles/cloudsql.client"
  member  = "serviceAccount:${google_service_account.app_sa.email}"
}
```

---

## Outputs

Each GCP resource exposes standardized outputs:

```python
GCP_RESOURCE_OUTPUTS = {
    'compute': {
        'id': 'instance_id',
        'name': 'name',
        'private_ip': 'network_interface.0.network_ip',
        'public_ip': 'network_interface.0.access_config.0.nat_ip',
        'self_link': 'self_link'
    },
    'storage_block': {
        'id': 'disk_id',
        'name': 'name',
        'self_link': 'self_link'
    },
    'storage_object': {
        'id': 'bucket_id',
        'name': 'name',
        'url': 'url',
        'self_link': 'self_link'
    },
    'database_cloudsql': {
        'id': 'instance_id',
        'connection_name': 'connection_name',
        'private_ip': 'private_ip_address',
        'name': 'name'
    },
    'network': {
        'id': 'network_id',
        'name': 'name',
        'self_link': 'self_link',
        'subnet_ids': 'subnetwork_ids'
    }
}
```

---

## Complete Example

Full translation of a capability to GCP resources:

```yaml
# Input: Web Application capability
capability:
  primitives:
    network:
      - name: main-network
        cidr: "10.0.0.0/16"

    compute:
      - name: app-server
        size: medium
        os: linux
        network: main-network
        scaling:
          min_instances: 2
          max_instances: 10

    database:
      - name: app-db
        engine: postgres
        version: "15"
        size: medium
        network: main-network
```

Generates GCP Terraform with:
- VPC Network + Subnets
- Firewall Rules
- Instance Template
- Managed Instance Group
- Autoscaler
- Health Check
- Cloud SQL PostgreSQL (db-custom-4-16384)
- Service Accounts + IAM bindings
- All cross-references resolved

Total estimated cost: ~$350-450/month

---

## Next Steps

1. Implement GCP translation functions
2. Create Terraform module library for GCP resources
3. Build validation for regional restrictions
4. Integrate with GCP pricing API
5. Add Workload Identity Federation for authentication
