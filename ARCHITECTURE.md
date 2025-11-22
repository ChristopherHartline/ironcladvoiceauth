# Architecture Overview

Complete data flow and component interaction diagram for the Multi-Cloud Abstraction Platform (CaaS).

## High-Level Architecture

```mermaid
graph TB
    subgraph "User Layer"
        USER[Platform Consumer]
        ADMIN[Platform Admin]
    end

    subgraph "Interface Layer"
        CLI[CLI / API]
        CATALOG[Service Catalog UI]
    end

    subgraph "Definition Layer"
        CAPS[Capability Definitions<br/>YAML]
        PARAMS[User Parameters]
    end

    subgraph "Processing Layer"
        EXPR[Expression Evaluator<br/>${parameters.x}]
        POLICY[Policy Engine<br/>Provider Selection]
        VALIDATE[Validation Engine<br/>Quotas, Rules]
    end

    subgraph "Translation Layer"
        AZURE_ADAPTER[Azure Adapter<br/>Primitive→ARM]
        GCP_ADAPTER[GCP Adapter<br/>Primitive→GCP]
        K8S_ADAPTER[K8s Adapter<br/>Primitive→K8s]
    end

    subgraph "Generation Layer"
        TF_GEN[Terraform Generator<br/>HCL Output]
        MODULE_LIB[Module Library<br/>Reusable TF]
    end

    subgraph "Execution Layer"
        CREDS[Credential Broker<br/>EntraID→Provider]
        TF_RUNNER[Terraform Runner<br/>Plan/Apply]
        STATE[State Management<br/>Remote Backend]
    end

    subgraph "Infrastructure Layer"
        AZURE[Azure<br/>Resources]
        GCP[GCP<br/>Resources]
        K8S[Kubernetes<br/>Workloads]
    end

    subgraph "Supporting Services"
        AVAIL_CHECK[Availability Checkers<br/>Azure/GCP APIs]
        COST_EST[Cost Estimator<br/>Pricing APIs]
        AUDIT[Audit Log<br/>All Operations]
    end

    USER -->|Requests Capability| CLI
    ADMIN -->|Defines Capabilities| CAPS
    USER -->|Browses| CATALOG
    CLI -->|Loads| CAPS
    CLI -->|Accepts| PARAMS

    CAPS --> EXPR
    PARAMS --> EXPR

    EXPR -->|Evaluated Config| POLICY
    POLICY -->|Selected Provider| VALIDATE

    VALIDATE -->|If Azure| AZURE_ADAPTER
    VALIDATE -->|If GCP| GCP_ADAPTER
    VALIDATE -->|If K8s| K8S_ADAPTER

    AZURE_ADAPTER --> TF_GEN
    GCP_ADAPTER --> TF_GEN
    K8S_ADAPTER --> TF_GEN

    TF_GEN -->|Uses| MODULE_LIB
    TF_GEN -->|Generated .tf| TF_RUNNER

    CREDS -->|Injects Auth| TF_RUNNER
    TF_RUNNER -->|Manages| STATE

    TF_RUNNER -->|Provisions| AZURE
    TF_RUNNER -->|Provisions| GCP
    TF_RUNNER -->|Deploys| K8S

    VALIDATE -.->|Checks| AVAIL_CHECK
    POLICY -.->|Estimates| COST_EST
    TF_RUNNER -.->|Logs| AUDIT

    style USER fill:#e1f5ff
    style ADMIN fill:#e1f5ff
    style AZURE fill:#0078d4,color:#fff
    style GCP fill:#4285f4,color:#fff
    style K8S fill:#326ce5,color:#fff
```

## Detailed Data Flow

### 1. Capability Definition (Admin)

```mermaid
sequenceDiagram
    participant Admin
    participant Editor
    participant Validator
    participant Catalog

    Admin->>Editor: Write capability YAML
    Editor->>Validator: Validate schema
    Validator->>Validator: Check primitive references
    Validator->>Validator: Validate expressions
    Validator-->>Admin: Validation errors (if any)
    Admin->>Catalog: Publish capability
    Catalog->>Catalog: Index for discovery
```

**Inputs:**
- Primitive schemas (compute, storage, database, network)
- Expression language syntax
- Parameter definitions

**Outputs:**
- Validated capability definition
- Service catalog entry

---

### 2. Deployment Request (User)

```mermaid
sequenceDiagram
    participant User
    participant CLI
    participant Catalog
    participant Policy
    participant Validator

    User->>CLI: caas deploy web-app --env prod
    CLI->>Catalog: Load capability "web-app"
    Catalog-->>CLI: Capability definition
    CLI->>User: Prompt for parameters
    User-->>CLI: Provide values
    CLI->>Policy: Determine provider
    Policy-->>CLI: Selected: azure:eastus2
    CLI->>Validator: Check quotas & policies
    Validator-->>CLI: Approved
    CLI->>User: Show deployment plan
    User-->>CLI: Confirm
```

**Inputs:**
- Capability name
- User parameters (overrides)
- Environment tag (dev/staging/prod)
- Target provider (optional)

**Outputs:**
- Validated deployment request
- Selected provider and region
- Approval to proceed

---

### 3. Translation & Generation

```mermaid
sequenceDiagram
    participant CLI
    participant ExprEval as Expression Evaluator
    participant Adapter as Provider Adapter
    participant TFGen as Terraform Generator
    participant ModLib as Module Library

    CLI->>ExprEval: Capability + Parameters
    ExprEval->>ExprEval: Resolve ${parameters.x}
    ExprEval->>ExprEval: Evaluate conditionals
    ExprEval->>ExprEval: Execute functions
    ExprEval-->>Adapter: Evaluated primitives

    Adapter->>Adapter: Map sizes (medium→D4s_v5)
    Adapter->>Adapter: Select OS images
    Adapter->>Adapter: Resolve cross-references
    Adapter-->>TFGen: Provider-specific resources

    TFGen->>ModLib: Load modules
    TFGen->>TFGen: Generate main.tf
    TFGen->>TFGen: Generate variables.tf
    TFGen->>TFGen: Generate outputs.tf
    TFGen-->>CLI: Terraform files (.tf)
```

**Inputs:**
- Capability definition (with expressions)
- Deployment parameters
- Provider selection

**Processing:**
1. **Expression Evaluation**: `${parameters.vm_size}` → `"medium"`
2. **Provider Mapping**: `medium` → `Standard_D4s_v5` (Azure) or `n2-standard-4` (GCP)
3. **Cross-Reference Resolution**: `network: main-network` → `azurerm_virtual_network.main_network.id`
4. **HCL Generation**: Build Terraform AST and serialize to `.tf` files

**Outputs:**
- `main.tf` - Primary resources
- `variables.tf` - Input variables
- `outputs.tf` - Exposed values
- `providers.tf` - Provider configuration
- `backend.tf` - State configuration

---

### 4. Execution & Provisioning

```mermaid
sequenceDiagram
    participant CLI
    participant CredBroker as Credential Broker
    participant Terraform
    participant Provider as Cloud Provider
    participant State as State Backend

    CLI->>CredBroker: Request credentials
    CredBroker->>CredBroker: Authenticate via EntraID
    CredBroker-->>CLI: Provider credentials

    CLI->>Terraform: terraform init
    Terraform->>State: Initialize remote state
    State-->>Terraform: Ready

    CLI->>Terraform: terraform plan
    Terraform->>Provider: Query existing resources
    Provider-->>Terraform: Current state
    Terraform-->>CLI: Execution plan (diff)

    CLI->>CLI: Display plan to user
    alt User approves
        CLI->>Terraform: terraform apply
        Terraform->>Provider: Create/update resources
        Provider-->>Terraform: Resource IDs
        Terraform->>State: Update state
        Terraform-->>CLI: Apply complete
        CLI->>CLI: Display outputs
    else User rejects
        CLI->>CLI: Abort deployment
    end
```

**Inputs:**
- Generated Terraform files
- Provider credentials (from EntraID)
- Remote state backend config

**Processing:**
1. **Init**: Download provider plugins, configure backend
2. **Plan**: Calculate diff between desired and current state
3. **Apply**: Execute changes via provider APIs
4. **State Update**: Record resource IDs and attributes

**Outputs:**
- Provisioned infrastructure
- Updated Terraform state
- Resource outputs (IPs, connection strings, etc.)

---

### 5. Cross-Cutting Concerns

```mermaid
graph LR
    subgraph "Security"
        AUTH[EntraID Authentication]
        SECRETS[Vault Integration]
        RBAC[Role-Based Access]
    end

    subgraph "Observability"
        AUDIT[Audit Logging]
        METRICS[Metrics Collection]
        ALERTS[Alert Rules]
    end

    subgraph "Optimization"
        COST[Cost Estimation]
        AVAIL[Availability Check]
        QUOTA[Quota Monitoring]
    end

    AUTH --> SECRETS
    SECRETS --> RBAC
    AUDIT --> METRICS
    METRICS --> ALERTS
    COST --> AVAIL
    AVAIL --> QUOTA
```

**Security:**
- Authentication: EntraID for users and service principals
- Secrets: User-managed vaults (Azure Key Vault, HashiCorp Vault)
- Authorization: RBAC for who can deploy what

**Observability:**
- Audit: Log all deployments, changes, deletions
- Metrics: Track deployment success rate, time, cost
- Alerts: Notify on failures, policy violations, quota limits

**Optimization:**
- Cost: Estimate before deployment, track actual spend
- Availability: Pre-flight checks for SKU availability
- Quotas: Monitor remaining capacity, request increases

---

## Component Details

### Expression Evaluator

**Responsibilities:**
- Parse `${}` expressions in YAML
- Evaluate conditionals (ternary, comparisons)
- Execute functions (lower, format, cidr_subnet, etc.)
- Build evaluation context from parameters, deployment metadata

**Technology:** Python with custom parser or library like `simpleeval`

---

### Provider Adapters

**Azure Adapter:**
- Maps: `medium` → `Standard_D4s_v5`
- Handles: Regional restrictions, naming conventions
- Outputs: ARM-compatible Terraform resources

**GCP Adapter:**
- Maps: `medium` → `n2-standard-4`
- Handles: Instance groups, autoscaling, service accounts
- Outputs: GCP-compatible Terraform resources

**Kubernetes Adapter:**
- Maps: `medium` → `1000m CPU / 2Gi RAM`
- Handles: Deployments, HPA, operators
- Outputs: Kubernetes manifests or Helm values

---

### Terraform Generator

**Input Format:** Provider-specific resource definitions (Python dicts)

**Output Format:** HCL (HashiCorp Configuration Language)

**Approach:** Hybrid
- Use templates for large blocks
- AST generation for composition
- Module library for reusable patterns

**Example:**
```python
resource = {
    'azurerm_linux_virtual_machine': {
        'app_vm': {
            'name': 'app-server',
            'size': 'Standard_D4s_v5',
            # ... more attributes
        }
    }
}

hcl = generate_hcl(resource)
# Output: resource "azurerm_linux_virtual_machine" "app_vm" { ... }
```

---

### Credential Broker

**Flow:**
1. User authenticates to CaaS platform via EntraID
2. Platform exchanges user token for provider credentials
3. Credentials injected as Terraform environment variables
4. Terraform uses credentials to provision resources

**Options:**
- **Azure**: Managed Identity or Service Principal
- **GCP**: Workload Identity Federation or Service Account
- **Kubernetes**: Kubeconfig or in-cluster service account

---

## Storage Architecture

### State Management

```
State Storage:
├── Azure Blob Storage (for Azure deployments)
├── GCS Bucket (for GCP deployments)
└── S3 / MinIO (for K8s deployments)

State Structure:
/deployments
  /user@example.com
    /myapp-prod-eastus2
      terraform.tfstate
    /myapp-dev-westus2
      terraform.tfstate
```

**Locking:** Use provider-native locking (Azure Blob lease, GCS object versioning)

### Generated Terraform

```
/generated
  /deployments
    /myapp-prod-eastus2
      ├── main.tf
      ├── variables.tf
      ├── outputs.tf
      ├── providers.tf
      ├── backend.tf
      └── terraform.tfvars
  /modules
    /azure
      /compute/vm
      /database/postgres
      /network/vnet
    /gcp
      /compute/instance
      /database/cloudsql
```

---

## Scale Considerations

| Aspect | Small Scale | Medium Scale | Large Scale |
|--------|-------------|--------------|-------------|
| **Users** | <50 | 50-500 | 500+ |
| **Deployments/day** | <10 | 10-100 | 100+ |
| **Capability Library** | 5-10 | 10-50 | 50+ |
| **State Storage** | Single bucket | Partitioned by user | Sharded by region |
| **Terraform Execution** | Synchronous | Queue-based | Distributed workers |
| **Credential Broker** | Simple passthrough | Cached tokens | Token vending service |

---

## Extension Points

### Adding a New Provider (e.g., AWS)

1. **Create adapter** (`design/adapters/aws-adapter.md`)
2. **Define mappings** (medium → t3.large, etc.)
3. **Build translator** (Python function: primitive → AWS resource)
4. **Create TF modules** (EC2, RDS, VPC, etc.)
5. **Add to provider selection** (policy engine)
6. **Build availability checker** (`tools/aws_availability.py`)

### Adding a New Primitive (e.g., Message Queue)

1. **Define schema** (`design/schemas/primitives.md`)
2. **Add to capability model** (how it's referenced)
3. **Extend adapters**:
   - Azure: Service Bus / Event Hubs
   - GCP: Pub/Sub
   - K8s: RabbitMQ / Kafka operator
4. **Create TF modules** for each provider
5. **Update expression language** (if new functions needed)

### Adding a New Capability

1. **Write YAML definition** (compose from primitives)
2. **Validate** (schema check, reference check)
3. **Test** (generate TF, validate with `terraform validate`)
4. **Document** (README, architecture diagram)
5. **Publish to catalog** (index, tag, cost estimate)

---

## Security Model

```mermaid
graph TD
    USER[User] -->|1. Authenticate| ENTRAID[EntraID]
    ENTRAID -->|2. JWT Token| CAAS[CaaS Platform]
    CAAS -->|3. Validate Token| ENTRAID
    CAAS -->|4. Check RBAC| POLICY[Policy Engine]
    POLICY -->|5. Authorized| CAAS
    CAAS -->|6. Request Provider Creds| CREDBROKER[Credential Broker]
    CREDBROKER -->|7. Exchange Token| AZURE_AD[Azure AD]
    AZURE_AD -->|8. Service Principal Creds| CREDBROKER
    CREDBROKER -->|9. Inject ENV vars| TERRAFORM[Terraform]
    TERRAFORM -->|10. Provision| AZURE[Azure Resources]

    style USER fill:#e1f5ff
    style AZURE fill:#0078d4,color:#fff
```

**Key Principles:**
- Users never see provider credentials directly
- Credentials are short-lived and scoped
- All operations are audited
- Least privilege access (RBAC)

---

## Deployment Lifecycle

```mermaid
stateDiagram-v2
    [*] --> Requested: User submits deployment
    Requested --> Validating: Check policies, quotas
    Validating --> Planning: Generate Terraform plan
    Planning --> PendingApproval: Show plan to user
    PendingApproval --> Provisioning: User approves
    PendingApproval --> Cancelled: User rejects
    Provisioning --> Running: Apply complete
    Provisioning --> Failed: Apply error
    Running --> Updating: User modifies parameters
    Updating --> Running: Apply complete
    Updating --> Failed: Apply error
    Running --> Destroying: User requests deletion
    Destroying --> Destroyed: Destroy complete
    Destroying --> Failed: Destroy error
    Failed --> Provisioning: Retry
    Cancelled --> [*]
    Destroyed --> [*]
```

---

## Technology Stack Summary

| Layer | Technology | Purpose |
|-------|------------|---------|
| **Interface** | Python Click / FastAPI | CLI and REST API |
| **Storage** | YAML files / PostgreSQL | Capability definitions, metadata |
| **Expression Engine** | Custom parser or simpleeval | Evaluate `${}` expressions |
| **Translation** | Python | Provider adapter logic |
| **Generation** | Jinja2 + python-hcl2 | Terraform HCL generation |
| **Execution** | Terraform CLI | Infrastructure provisioning |
| **State** | Azure Blob / GCS / S3 | Terraform remote state |
| **Auth** | EntraID / OAuth 2.0 | User authentication |
| **Observability** | OpenTelemetry / Prometheus | Metrics and tracing |

---

## Success Metrics

| Metric | Target |
|--------|--------|
| Time to deploy capability | <5 minutes |
| Deployment success rate | >95% |
| Cost accuracy (estimated vs actual) | ±10% |
| User satisfaction (NPS) | >50 |
| Capability catalog size | 20+ capabilities |
| Provider coverage | 3+ providers |
| Active users | Track monthly |
