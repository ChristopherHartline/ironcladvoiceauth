# Capability Composition Model

This document describes how platform admins compose capabilities from primitives, and how users deploy them.

## Overview

A **capability** is a named, parameterized collection of primitives that delivers a complete functional unit. Users deploy capabilities without needing to understand the underlying infrastructure.

```
Admin defines:     "DataScienceWorkbench" = compute + storage + database + network
User requests:     "Deploy DataScienceWorkbench in Azure West US 2"
System generates:  Terraform for Azure VM, Managed Disk, PostgreSQL, VNet, NSG...
```

---

## Capability Definition Structure

### Schema

```yaml
capability:
  # Metadata
  name: string                    # Unique identifier
  display_name: string            # Human-readable name for catalog
  description: string             # What this capability provides
  version: string                 # Semantic version
  category: string                # Catalog category (e.g., "Data Science", "Web Apps")
  icon: string                    # Optional icon reference

  # Authoring
  author: string                  # Team or individual
  created: datetime
  updated: datetime

  # Parameters (user-configurable)
  parameters:
    - name: string
      type: string | integer | boolean | enum
      description: string
      default: any                # Default value
      required: boolean
      enum_values: [any]          # For enum type
      validation:                 # Optional validation rules
        min: number
        max: number
        pattern: string           # Regex for string validation

  # Provider constraints
  providers:
    allowed: [azure | gcp | kubernetes]  # Which providers support this
    default: string               # Default provider if user doesn't specify

  # The primitives that compose this capability
  primitives:
    networks: [NetworkPrimitive]
    storage: [StoragePrimitive]
    databases: [DatabasePrimitive]
    compute: [ComputePrimitive]

  # Outputs exposed to users
  outputs:
    - name: string
      description: string
      value: string               # Expression referencing primitive outputs

  # Tags applied to all resources
  tags:
    key: value

  # Lifecycle hooks (optional)
  hooks:
    pre_deploy: string            # Script to run before deployment
    post_deploy: string           # Script to run after deployment
    pre_destroy: string           # Script to run before destruction
```

---

## Example: Data Science Workbench

A complete capability definition for a data science environment:

```yaml
capability:
  name: data-science-workbench
  display_name: "Data Science Workbench"
  description: |
    A pre-configured environment for data science work including:
    - Burstable VM with Python/R/Julia pre-installed
    - Persistent storage for datasets and notebooks
    - PostgreSQL database for structured data
    - Private network with secure access
  version: "1.0.0"
  category: "Data Science"

  author: "Platform Team"
  created: "2024-01-15T00:00:00Z"
  updated: "2024-01-15T00:00:00Z"

  # User-configurable parameters
  parameters:
    - name: vm_size
      type: enum
      description: "Compute size for the workbench VM"
      default: medium
      enum_values: [small, medium, large, xlarge]

    - name: storage_size_gb
      type: integer
      description: "Storage size for datasets in GB"
      default: 100
      validation:
        min: 50
        max: 2000

    - name: db_size
      type: enum
      description: "Database tier"
      default: small
      enum_values: [small, medium, large]

    - name: enable_gpu
      type: boolean
      description: "Enable GPU for ML workloads"
      default: false

    - name: allowed_ip_ranges
      type: string
      description: "CIDR ranges allowed to access (comma-separated)"
      default: "0.0.0.0/0"

  # Supported providers
  providers:
    allowed: [azure, gcp]
    default: azure

  # Primitive definitions
  primitives:
    networks:
      - name: workbench-network
        cidr: "10.100.0.0/16"
        subnets:
          - name: compute-subnet
            cidr: "10.100.1.0/24"
            type: private
          - name: data-subnet
            cidr: "10.100.2.0/24"
            type: database
        firewall_rules:
          - name: allow-ssh
            direction: inbound
            priority: 100
            action: allow
            source: "${parameters.allowed_ip_ranges}"
            destination: compute-subnet
            port: "22"
            protocol: tcp
          - name: allow-jupyter
            direction: inbound
            priority: 110
            action: allow
            source: "${parameters.allowed_ip_ranges}"
            destination: compute-subnet
            port: "8888"
            protocol: tcp
          - name: compute-to-db
            direction: inbound
            priority: 200
            action: allow
            source: compute-subnet
            destination: data-subnet
            port: "5432"
            protocol: tcp

    storage:
      - name: datasets
        type: block
        size_gb: "${parameters.storage_size_gb}"
        performance: premium
        redundancy: zone
        encryption:
          enabled: true
          key_source: platform

    databases:
      - name: workbench-db
        engine: postgres
        version: "15"
        size: "${parameters.db_size}"
        storage_gb: 50
        high_availability: false
        backup:
          enabled: true
          retention_days: 7
        network: workbench-network
        public_access: false

    compute:
      - name: workbench-vm
        type: vm
        size: "${parameters.vm_size}"
        burstable: true
        os: linux
        gpu:
          enabled: "${parameters.enable_gpu}"
          type: standard
        network: workbench-network
        storage:
          - datasets
        startup_script: |
          #!/bin/bash
          # Install data science tools
          apt-get update
          apt-get install -y python3-pip python3-venv
          pip3 install jupyterlab pandas numpy scikit-learn

          # Start JupyterLab
          jupyter lab --ip=0.0.0.0 --no-browser --allow-root &
        environment:
          DATABASE_HOST: "${primitives.databases.workbench-db.host}"
          DATABASE_PORT: "5432"
          DATABASE_NAME: "workbench"

  # Values exposed to users after deployment
  outputs:
    - name: vm_ip
      description: "IP address to connect to workbench"
      value: "${primitives.compute.workbench-vm.public_ip}"
    - name: jupyter_url
      description: "JupyterLab URL"
      value: "http://${primitives.compute.workbench-vm.public_ip}:8888"
    - name: db_connection_string
      description: "PostgreSQL connection string"
      value: "postgresql://admin@${primitives.databases.workbench-db.host}:5432/workbench"

  # Resource tags
  tags:
    capability: data-science-workbench
    managed-by: caas
```

---

## User Deployment Request

When a user deploys a capability, they submit a deployment request:

### Schema

```yaml
deployment:
  # What to deploy
  capability: string              # Capability name
  version: string                 # Optional: specific version

  # Where to deploy
  provider: azure | gcp | kubernetes
  region: string                  # Provider-specific region

  # User identity
  requested_by: string            # EntraID user/service principal

  # Parameter overrides
  parameters:
    key: value                    # Override capability defaults

  # Deployment metadata
  name: string                    # User's name for this deployment
  environment: string             # e.g., "dev", "prod"
  tags:
    key: value                    # Additional tags
```

### Example Request

```yaml
deployment:
  capability: data-science-workbench
  version: "1.0.0"

  provider: azure
  region: westus2

  requested_by: "jane.doe@company.com"

  parameters:
    vm_size: large
    storage_size_gb: 500
    enable_gpu: true
    allowed_ip_ranges: "10.0.0.0/8,192.168.1.0/24"

  name: "jane-ml-workbench"
  environment: "dev"
  tags:
    project: "customer-churn-model"
    cost-center: "DS-001"
```

---

## Composition Patterns

### Pattern 1: Tiered Capabilities

Offer the same capability in different tiers:

```yaml
# Small tier
capability:
  name: web-app-small
  primitives:
    compute:
      - name: web-server
        size: small
        scaling:
          max_instances: 2

# Enterprise tier
capability:
  name: web-app-enterprise
  primitives:
    compute:
      - name: web-server
        size: xlarge
        scaling:
          max_instances: 20
    databases:
      - name: app-db
        high_availability: true
        read_replicas: 2
```

### Pattern 2: Composed Capabilities

Build capabilities from other capabilities (inheritance):

```yaml
capability:
  name: web-app-with-monitoring
  extends: web-app-standard      # Inherit from base capability

  primitives:
    # Additional primitives
    compute:
      - name: monitoring-agent
        type: container
        size: micro
        # ... monitoring config
```

### Pattern 3: Multi-Region Capabilities

Deploy across regions for HA:

```yaml
capability:
  name: global-web-app

  parameters:
    - name: primary_region
      type: string
    - name: secondary_region
      type: string

  primitives:
    # Primary region resources
    compute:
      - name: primary-servers
        region: "${parameters.primary_region}"
        # ...

    # Secondary region resources
      - name: secondary-servers
        region: "${parameters.secondary_region}"
        # ...

    # Global load balancer
    network:
      - name: global-lb
        load_balancer:
          type: global
          backends:
            - primary-servers
            - secondary-servers
```

---

## Service Catalog Integration

Capabilities are published to the Service Catalog for discovery:

```yaml
catalog_entry:
  capability: data-science-workbench

  # Display information
  display:
    title: "Data Science Workbench"
    short_description: "Pre-configured ML/DS environment"
    icon: "microscope"
    tags: ["data-science", "ml", "jupyter", "python"]

  # Pricing/cost estimates
  cost_estimate:
    azure:
      monthly_usd: 150-800        # Range based on parameters
    gcp:
      monthly_usd: 140-750

  # Documentation
  docs:
    getting_started: "docs/workbench-quickstart.md"
    architecture: "docs/workbench-architecture.md"

  # Governance
  approval_required: false        # Or specify approver groups
  max_deployments_per_user: 3
```

---

## Lifecycle Management

### States

```
PENDING → PROVISIONING → RUNNING → UPDATING → RUNNING
                ↓            ↓          ↓
             FAILED      DESTROYING  FAILED
                           ↓
                       DESTROYED
```

### Operations

| Operation | Description |
|-----------|-------------|
| Deploy    | Create new deployment from capability |
| Update    | Modify parameters (triggers Terraform apply) |
| Scale     | Adjust scaling parameters |
| Stop      | Deallocate compute (preserve storage/data) |
| Start     | Reallocate compute |
| Destroy   | Remove all resources |

---

## Expression Language

Parameters and primitive references use a simple expression syntax:

| Expression | Description | Example |
|------------|-------------|---------|
| `${parameters.name}` | User parameter | `${parameters.vm_size}` |
| `${primitives.type.name.attr}` | Primitive output | `${primitives.compute.vm.public_ip}` |
| `${env.name}` | Environment variable | `${env.SUBSCRIPTION_ID}` |
| `${deployment.name}` | Deployment metadata | `${deployment.region}` |

**Conditional expressions** (future):
```yaml
size: "${parameters.enable_gpu ? 'xlarge' : parameters.vm_size}"
```

---

## Validation Rules

The system validates capability definitions:

1. **Schema validation** - Required fields, correct types
2. **Reference validation** - All primitive references exist
3. **Provider compatibility** - Primitives supported by allowed providers
4. **Parameter validation** - Defaults within validation rules
5. **Security validation** - No overly permissive firewall rules (policy engine)

---

## Open Questions

1. **Versioning strategy**: How do we handle breaking changes to capabilities?
2. **Deprecation**: How do we migrate users when a capability is deprecated?
3. **Testing**: How do admins test capabilities before publishing?
4. **Approval workflows**: Should some capabilities require approval before deployment?
5. **Cost controls**: How do we enforce budget limits on deployments?
6. **Secrets management**: How do capabilities reference secrets (DB passwords)?
