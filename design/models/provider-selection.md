# Provider Selection Logic

This document describes how the platform determines which provider (Azure, GCP, or Kubernetes/on-prem) to use for a deployment.

## Overview

Provider selection can be:
1. **Explicit** - User specifies the target provider
2. **Policy-driven** - Organizational rules dictate provider
3. **Optimized** - System selects based on criteria (cost, latency, etc.)

Most deployments will use explicit or policy-driven selection. Optimization is an advanced feature.

---

## Selection Hierarchy

```
User Request
     ↓
┌─────────────────┐
│ User Specified? │ → Yes → Use specified provider
└────────┬────────┘
         ↓ No
┌─────────────────┐
│ Policy Match?   │ → Yes → Apply policy rules
└────────┬────────┘
         ↓ No
┌─────────────────┐
│ Capability      │ → Use capability's default provider
│ Default?        │
└─────────────────┘
```

---

## Selection Factors

### 1. User Preference / Mandate

**When to use**: User or team has explicit requirements.

```yaml
deployment:
  capability: web-app
  provider: azure              # Explicit selection
  region: eastus2
```

**Use cases**:
- Existing cloud contracts/commitments
- Team expertise in specific cloud
- Integration with existing resources in that cloud

---

### 2. Organizational Policy

**When to use**: Compliance, governance, or business rules.

#### Policy Schema

```yaml
provider_policy:
  name: string
  description: string
  priority: integer            # Lower = higher priority

  # Conditions that trigger this policy
  conditions:
    users: [string]            # User or group patterns
    capabilities: [string]     # Capability patterns
    environments: [string]     # dev, staging, prod
    tags:
      key: value

  # What the policy enforces
  rules:
    allowed_providers: [string]
    denied_providers: [string]
    required_provider: string
    required_regions: [string]
    denied_regions: [string]
```

#### Example Policies

**Data Residency Compliance**:
```yaml
provider_policy:
  name: eu-data-residency
  description: "EU user data must stay in EU regions"
  priority: 10

  conditions:
    tags:
      data-classification: pii
      data-region: eu

  rules:
    required_regions:
      - azure:westeurope
      - azure:northeurope
      - gcp:europe-west1
      - gcp:europe-west4
```

**Production Workload Restrictions**:
```yaml
provider_policy:
  name: prod-azure-only
  description: "Production workloads must use Azure"
  priority: 20

  conditions:
    environments: [prod]

  rules:
    required_provider: azure
    required_regions:
      - eastus2
      - westus2
```

**Cost Center Allocation**:
```yaml
provider_policy:
  name: research-team-gcp
  description: "Research team uses GCP for ML workloads"
  priority: 30

  conditions:
    users: ["research-*@company.com"]
    capabilities: ["*ml*", "*data-science*"]

  rules:
    required_provider: gcp
```

**On-Premises First**:
```yaml
provider_policy:
  name: on-prem-preferred
  description: "Use on-prem K8s when possible"
  priority: 100

  conditions:
    environments: [dev, staging]

  rules:
    allowed_providers: [kubernetes, azure, gcp]
    # Kubernetes checked first due to optimization rules
```

---

### 3. Data Residency & Compliance

Critical for regulated industries and global operations.

| Requirement | Solution |
|-------------|----------|
| GDPR (EU) | Restrict to EU regions |
| Data sovereignty | Country-specific regions |
| Industry regulations | Compliant provider/region combinations |
| Air-gapped | On-premises Kubernetes only |

**Implementation**: Policies tag resources with data classification, policies enforce region constraints.

---

### 4. Cost Optimization

**When to use**: Budget-conscious deployments, development environments.

#### Cost Factors

| Factor | Consideration |
|--------|---------------|
| Compute pricing | GCP sustained use vs Azure reserved |
| Egress costs | Cross-region, cross-cloud, internet |
| Storage pricing | Hot/cold tiers, retrieval costs |
| Licensing | Windows, SQL Server (BYOL options) |
| Spot/Preemptible | Fault-tolerant workloads |

#### Cost Optimization Strategy

```yaml
optimization_strategy:
  name: cost-optimized

  preferences:
    - factor: compute_cost
      weight: 0.4
    - factor: storage_cost
      weight: 0.3
    - factor: egress_cost
      weight: 0.2
    - factor: existing_commitments  # Reserved instances
      weight: 0.1
```

**Note**: Real cost optimization requires integration with cloud pricing APIs and historical usage data.

---

### 5. Latency & Proximity

**When to use**: User-facing applications, real-time systems.

#### Considerations

| Scenario | Strategy |
|----------|----------|
| User proximity | Deploy near user population |
| Data source proximity | Deploy near existing data |
| Inter-service latency | Co-locate dependent services |
| Hybrid connectivity | Use provider with existing ExpressRoute/Interconnect |

#### Example

```yaml
deployment:
  capability: api-gateway

  optimization:
    strategy: latency
    targets:
      - type: user_population
        location: "US East Coast"
      - type: existing_service
        name: legacy-api
        provider: azure
        region: eastus
```

---

### 6. Feature Availability

Some capabilities require provider-specific features:

| Capability Need | Provider Consideration |
|-----------------|------------------------|
| SQL Server | Azure (native) or GCP (Cloud SQL) |
| TPU for ML | GCP only |
| Azure AD integration | Azure preferred |
| Anthos/GKE | GCP or on-prem with Anthos |
| Specific GPU types | Check availability by region |

**Implementation**: Capability definitions specify required features; provider selection filters to compatible providers.

```yaml
capability:
  name: ml-training-tpu

  requirements:
    features:
      - tpu                    # Only GCP supports this

  providers:
    allowed: [gcp]             # Automatically constrained
```

---

### 7. Capacity & Quotas

Real-world constraints:

- **Cloud quotas**: vCPU limits, GPU availability
- **On-prem capacity**: Physical resource limits
- **Reserved capacity**: Pre-purchased commitments

```yaml
provider_status:
  azure:
    eastus2:
      gpu_available: 12
      vcpu_quota_remaining: 500
  gcp:
    us-east1:
      gpu_available: 0         # Quota exhausted
      vcpu_quota_remaining: 200
  kubernetes:
    on-prem-cluster:
      gpu_available: 8
      allocatable_cpu: 64
```

---

### 8. Existing Resource Integration

Deploy near existing resources to minimize complexity and cost:

| Existing Resource | Recommended Action |
|-------------------|-------------------|
| VNet/VPC with peering | Same provider/region |
| Database | Same provider (avoid cross-cloud DB connections) |
| Identity (EntraID) | Azure or federated |
| Shared storage | Same provider |

---

## Selection Algorithm

### Pseudocode

```python
def select_provider(deployment_request):
    # 1. Check explicit user selection
    if deployment_request.provider:
        if is_valid(deployment_request.provider, deployment_request.capability):
            return deployment_request.provider
        else:
            raise Error("Selected provider doesn't support capability")

    # 2. Get candidate providers
    candidates = deployment_request.capability.allowed_providers

    # 3. Apply organizational policies
    for policy in get_matching_policies(deployment_request):
        candidates = apply_policy(candidates, policy)
        if not candidates:
            raise Error(f"Policy {policy.name} eliminated all providers")

    # 4. Check feature requirements
    candidates = filter_by_features(candidates, deployment_request.capability)

    # 5. Check capacity
    candidates = filter_by_capacity(candidates, deployment_request)

    # 6. If multiple candidates, apply optimization
    if len(candidates) > 1 and deployment_request.optimization:
        return optimize_selection(candidates, deployment_request.optimization)

    # 7. Use capability default or first available
    if deployment_request.capability.default_provider in candidates:
        return deployment_request.capability.default_provider

    return candidates[0]
```

---

## Configuration Examples

### Scenario 1: Enterprise with Compliance Requirements

```yaml
# Global policies
provider_policies:
  - name: production-azure
    priority: 10
    conditions:
      environments: [prod]
    rules:
      required_provider: azure

  - name: pci-compliance
    priority: 5
    conditions:
      tags:
        compliance: pci
    rules:
      required_regions:
        - azure:eastus2    # PCI-compliant regions
        - azure:westus2

  - name: dev-cost-optimize
    priority: 100
    conditions:
      environments: [dev]
    rules:
      allowed_providers: [kubernetes, gcp, azure]
      # Preference: on-prem for dev to save costs
```

### Scenario 2: Multi-Cloud Resilience

```yaml
# Capability definition for HA
capability:
  name: resilient-web-app

  parameters:
    - name: primary_provider
      type: enum
      enum_values: [azure, gcp]
    - name: secondary_provider
      type: enum
      enum_values: [azure, gcp]

  # Validation: providers must be different
  validation:
    rule: "${parameters.primary_provider} != ${parameters.secondary_provider}"
    message: "Primary and secondary providers must be different for resilience"
```

### Scenario 3: On-Premises Preferred

```yaml
# Policy: Use on-prem when possible
provider_policy:
  name: on-prem-first
  priority: 50

  conditions:
    capabilities: ["*"]

  rules:
    provider_preference:
      - kubernetes        # First choice
      - azure            # Fallback
      - gcp

  # Only use cloud if on-prem lacks capacity
  fallback_condition:
    kubernetes:
      min_available_cpu: 4
      min_available_memory_gb: 16
```

---

## User Experience

### Explicit Selection (Simple)

```bash
caas deploy data-science-workbench --provider azure --region westus2
```

### Policy-Driven (Automatic)

```bash
caas deploy data-science-workbench --environment prod
# System: "Selected azure:eastus2 based on 'production-azure' policy"
```

### Optimized Selection (Advanced)

```bash
caas deploy web-app --optimize-for cost
# System: "Selected gcp:us-central1 (estimated $45/mo vs azure:eastus $52/mo)"
```

### Dry-Run to Preview Selection

```bash
caas deploy web-app --dry-run
# Output:
# Provider selection:
#   - User specified: none
#   - Matching policies: ['on-prem-first']
#   - Capability default: azure
#   - Selected: kubernetes (on-prem-cluster-1)
#   - Reason: Policy 'on-prem-first' with sufficient capacity
```

---

## Open Questions

1. **Multi-provider deployments**: Can a single capability span multiple providers? (e.g., compute on GCP, database on Azure)
2. **Provider failover**: If primary provider fails, should system auto-failover?
3. **Cost estimation accuracy**: How do we keep pricing data current?
4. **Quota management**: Should we pre-reserve capacity for approved deployments?
5. **User overrides**: Can users override policies (with approval)?
6. **Selection transparency**: How much detail do we show users about why a provider was selected?

---

## Implementation Phases

### Phase 1: Explicit Selection
- User specifies provider and region
- Basic validation (capability supports provider)

### Phase 2: Policy Engine
- Define and apply organizational policies
- Policy conflict resolution

### Phase 3: Capacity Awareness
- Track quotas and availability
- Block deployments that exceed capacity

### Phase 4: Cost Optimization
- Integrate pricing APIs
- Historical usage analysis
- Recommendations and auto-selection
