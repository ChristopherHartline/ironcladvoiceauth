# Terraform Generation Engine

This document describes how the platform translates abstract capability definitions into provider-specific Terraform configurations.

## Overview

The Terraform Generation Engine is the "compiler" of the CaaS platform:
- **Input**: Capability definition + deployment request (abstract)
- **Output**: Provider-specific Terraform `.tf` files (concrete)

```
Capability YAML → Expression Evaluation → Provider Translation → HCL Generation → Terraform Files
```

---

## Design Principles

1. **Auditable output**: Generated Terraform must be human-readable and reviewable
2. **No hidden magic**: All resources explicitly declared in output
3. **Standard Terraform**: Use standard modules and providers (no custom plugins)
4. **Idempotent**: Same input always produces same output
5. **Modular**: Use Terraform modules for reusability

---

## Architecture

```
┌─────────────────────────────────────┐
│   Capability Definition (YAML)     │
│   + Deployment Request              │
└─────────────┬───────────────────────┘
              │
              ▼
┌─────────────────────────────────────┐
│   Expression Evaluator              │
│   - Resolve ${parameters.x}         │
│   - Evaluate conditionals           │
│   - Execute functions               │
└─────────────┬───────────────────────┘
              │
              ▼
┌─────────────────────────────────────┐
│   Provider Translator               │
│   - Map abstract→concrete           │
│   - Apply provider-specific logic   │
│   - Handle cross-references         │
└─────────────┬───────────────────────┘
              │
              ▼
┌─────────────────────────────────────┐
│   HCL Generator                     │
│   - Build Terraform AST             │
│   - Generate .tf files              │
│   - Create variables.tf             │
│   - Create outputs.tf               │
└─────────────┬───────────────────────┘
              │
              ▼
┌─────────────────────────────────────┐
│   Generated Terraform Files         │
│   ├── main.tf                       │
│   ├── variables.tf                  │
│   ├── outputs.tf                    │
│   ├── providers.tf                  │
│   └── terraform.tfvars              │
└─────────────────────────────────────┘
```

---

## Phase 1: Expression Evaluation

Before translation, resolve all expressions in the capability definition.

### Input

```yaml
capability:
  name: web-app
  primitives:
    compute:
      - name: "${lower(format('%s-vm', deployment.name))}"
        size: "${parameters.vm_size}"
        scaling:
          max_instances: "${parameters.environment == 'prod' ? 10 : 3}"
```

### Process

1. Build evaluation context:
```python
context = {
    'parameters': {
        'vm_size': 'medium',
        'environment': 'prod'
    },
    'deployment': {
        'name': 'MyApp',
        'region': 'eastus2',
        'provider': 'azure'
    }
}
```

2. Walk the YAML tree and evaluate expressions:
```python
name = evaluate("${lower(format('%s-vm', deployment.name))}", context)
# Result: "myapp-vm"

size = evaluate("${parameters.vm_size}", context)
# Result: "medium"

max_instances = evaluate("${parameters.environment == 'prod' ? 10 : 3}", context)
# Result: 10
```

### Output (Evaluated)

```yaml
capability:
  name: web-app
  primitives:
    compute:
      - name: "myapp-vm"
        size: "medium"
        scaling:
          max_instances: 10
```

---

## Phase 2: Provider Translation

Map abstract primitives to provider-specific resources.

### Translation Tables

Each provider has translation tables for primitive → resource mappings.

#### Azure Translation Example

```python
AZURE_COMPUTE_MAPPING = {
    'micro': {
        'vm': 'Standard_B1s',
        'specs': {'vcpu': 1, 'memory_gb': 1}
    },
    'small': {
        'vm': 'Standard_B2s',
        'burstable_vm': 'Standard_B2s',
        'specs': {'vcpu': 2, 'memory_gb': 4}
    },
    'medium': {
        'vm': 'Standard_D4s_v5',
        'burstable_vm': 'Standard_B4ms',
        'specs': {'vcpu': 4, 'memory_gb': 16}
    },
    'large': {
        'vm': 'Standard_D8s_v5',
        'burstable_vm': 'Standard_B8ms',
        'specs': {'vcpu': 8, 'memory_gb': 32}
    },
    # ... more sizes
}

AZURE_DATABASE_MAPPING = {
    'postgres': {
        'resource_type': 'azurerm_postgresql_flexible_server',
        'sizes': {
            'small': 'B_Standard_B2s',
            'medium': 'GP_Standard_D4s_v3',
            'large': 'GP_Standard_D8s_v3'
        }
    },
    'mysql': {
        'resource_type': 'azurerm_mysql_flexible_server',
        # ...
    }
}

AZURE_STORAGE_MAPPING = {
    'block': {
        'resource_type': 'azurerm_managed_disk',
        'sku': {
            'standard': 'Standard_LRS',
            'premium': 'Premium_LRS'
        }
    },
    'object': {
        'resource_type': 'azurerm_storage_account',
        'tier': 'Standard',
        'replication': {
            'local': 'LRS',
            'zone': 'ZRS',
            'region': 'GRS',
            'geo': 'GZRS'
        }
    }
}
```

### Translation Process

```python
def translate_compute_primitive(primitive: dict, provider: str, region: str) -> dict:
    """Translate abstract compute to provider-specific"""

    if provider == 'azure':
        # Select VM size
        size_key = primitive['size']
        if primitive.get('burstable', False):
            vm_size = AZURE_COMPUTE_MAPPING[size_key]['burstable_vm']
        else:
            vm_size = AZURE_COMPUTE_MAPPING[size_key]['vm']

        # Build Azure resource
        return {
            'type': 'azurerm_linux_virtual_machine',
            'name': primitive['name'],
            'size': vm_size,
            'location': region,
            'os_disk': {
                'caching': 'ReadWrite',
                'storage_account_type': 'Premium_LRS'
            },
            'source_image_reference': _get_image(primitive['os']),
            'admin_username': 'adminuser',
            # ... more Azure-specific config
        }

    elif provider == 'gcp':
        # GCP translation
        machine_type = GCP_COMPUTE_MAPPING[primitive['size']]
        return {
            'type': 'google_compute_instance',
            'name': primitive['name'],
            'machine_type': machine_type,
            'zone': _region_to_zone(region),
            'boot_disk': {
                'initialize_params': {
                    'image': _get_gcp_image(primitive['os'])
                }
            },
            # ... more GCP-specific config
        }
```

### Cross-Reference Resolution

Primitives reference each other:

```yaml
compute:
  - name: app-vm
    network: main-network    # Reference to network primitive
    storage:
      - app-data            # Reference to storage primitive
```

The translator must resolve these to Terraform resource references:

```hcl
resource "azurerm_linux_virtual_machine" "app_vm" {
  name                = "app-vm"
  network_interface_ids = [azurerm_network_interface.app_vm_nic.id]

  # Storage attachment (separate resource)
}

resource "azurerm_network_interface" "app_vm_nic" {
  name                = "app-vm-nic"
  subnet_id          = azurerm_subnet.main_network_subnet.id
}
```

---

## Phase 3: HCL Generation

Convert the translated resources into Terraform HCL syntax.

### Approach: Template-Based vs AST-Based

#### Option A: Template-Based (Jinja2/Mako)

```python
from jinja2 import Template

VM_TEMPLATE = Template("""
resource "azurerm_linux_virtual_machine" "{{ name }}" {
  name                = "{{ resource_name }}"
  location            = "{{ location }}"
  resource_group_name = azurerm_resource_group.main.name
  size                = "{{ vm_size }}"

  network_interface_ids = [
    azurerm_network_interface.{{ name }}_nic.id,
  ]

  os_disk {
    caching              = "{{ os_disk.caching }}"
    storage_account_type = "{{ os_disk.storage_account_type }}"
  }

  source_image_reference {
    publisher = "{{ image.publisher }}"
    offer     = "{{ image.offer }}"
    sku       = "{{ image.sku }}"
    version   = "{{ image.version }}"
  }

  admin_username = "{{ admin_username }}"

  admin_ssh_key {
    username   = "{{ admin_username }}"
    public_key = var.ssh_public_key
  }

  {% if startup_script %}
  custom_data = base64encode(<<-EOF
{{ startup_script | indent(4) }}
EOF
  )
  {% endif %}

  tags = {{ tags | tojson }}
}
""")

# Render
hcl = VM_TEMPLATE.render(
    name="app_vm",
    resource_name="myapp-vm",
    location="eastus2",
    vm_size="Standard_D4s_v5",
    # ... more parameters
)
```

**Pros**: Easy to write, readable templates
**Cons**: No syntax validation, easy to break HCL, hard to test

#### Option B: AST-Based (python-hcl2, pyhcl)

```python
from hcl2 import HCLWriter

writer = HCLWriter()

vm_resource = {
    'resource': {
        'azurerm_linux_virtual_machine': {
            'app_vm': {
                'name': 'myapp-vm',
                'location': 'eastus2',
                'resource_group_name': '${azurerm_resource_group.main.name}',
                'size': 'Standard_D4s_v5',
                'network_interface_ids': [
                    '${azurerm_network_interface.app_vm_nic.id}'
                ],
                'os_disk': {
                    'caching': 'ReadWrite',
                    'storage_account_type': 'Premium_LRS'
                },
                # ... more fields
            }
        }
    }
}

hcl = writer.write(vm_resource)
```

**Pros**: Syntax-correct HCL, programmatic, testable
**Cons**: More verbose, less readable, harder to maintain

#### **Recommended: Hybrid Approach**

Use templates for large blocks, AST for composition:

```python
# Module templates (tested, versioned)
MODULES = {
    'azure-vm': 'modules/azure/compute/vm',
    'azure-database': 'modules/azure/database/postgres',
    # ...
}

# Generate module calls (AST)
def generate_vm_module_call(name, config):
    return {
        'module': {
            name: {
                'source': MODULES['azure-vm'],
                'name': config['name'],
                'size': config['size'],
                'location': config['location'],
                # ... pass parameters
            }
        }
    }
```

---

## Phase 4: File Structure

Generated Terraform follows a standard structure:

```
generated/
├── deployments/
│   └── myapp-prod-eastus2/
│       ├── main.tf           # Main resources
│       ├── variables.tf      # Input variables
│       ├── outputs.tf        # Output values
│       ├── providers.tf      # Provider configuration
│       ├── terraform.tfvars  # Variable values
│       └── backend.tf        # State backend config
└── modules/
    ├── azure/
    │   ├── compute/
    │   │   └── vm/
    │   │       ├── main.tf
    │   │       ├── variables.tf
    │   │       └── outputs.tf
    │   ├── database/
    │   └── network/
    └── gcp/
        └── ...
```

### main.tf

```hcl
# Generated by CaaS Platform
# Capability: web-app-standard
# Deployment: myapp-prod-eastus2
# Generated: 2025-01-15T10:30:00Z

terraform {
  required_version = ">= 1.6"
  required_providers {
    azurerm = {
      source  = "hashicorp/azurerm"
      version = "~> 3.0"
    }
  }
}

resource "azurerm_resource_group" "main" {
  name     = "rg-myapp-prod-eastus2"
  location = "eastus2"

  tags = {
    capability    = "web-app-standard"
    deployment_id = "myapp-prod-eastus2"
    managed_by    = "caas"
    environment   = "prod"
  }
}

module "app_vm" {
  source = "../../modules/azure/compute/vm"

  name                = "myapp-vm"
  resource_group_name = azurerm_resource_group.main.name
  location            = azurerm_resource_group.main.location

  vm_size          = "Standard_D4s_v5"
  os_type          = "linux"
  admin_username   = "adminuser"
  ssh_public_key   = var.ssh_public_key

  subnet_id        = module.network.subnet_ids["app-subnet"]

  startup_script   = file("${path.module}/scripts/startup.sh")

  tags = azurerm_resource_group.main.tags
}

module "network" {
  source = "../../modules/azure/network/vnet"

  name                = "vnet-myapp"
  resource_group_name = azurerm_resource_group.main.name
  location            = azurerm_resource_group.main.location

  address_space = ["10.0.0.0/16"]

  subnets = {
    "app-subnet" = {
      address_prefixes = ["10.0.1.0/24"]
    }
  }

  tags = azurerm_resource_group.main.tags
}

module "database" {
  source = "../../modules/azure/database/postgres"

  name                = "psql-myapp"
  resource_group_name = azurerm_resource_group.main.name
  location            = azurerm_resource_group.main.location

  sku_name           = "GP_Standard_D4s_v3"
  storage_mb         = 102400
  postgresql_version = "15"

  high_availability_enabled = true
  backup_retention_days     = 7

  delegated_subnet_id = module.network.subnet_ids["db-subnet"]

  administrator_login    = "pgadmin"
  administrator_password = var.database_password  # From vault

  tags = azurerm_resource_group.main.tags
}
```

### variables.tf

```hcl
# Generated variables

variable "ssh_public_key" {
  description = "SSH public key for VM access"
  type        = string
  sensitive   = true
}

variable "database_password" {
  description = "PostgreSQL administrator password"
  type        = string
  sensitive   = true
}

variable "tags" {
  description = "Additional tags to apply to resources"
  type        = map(string)
  default     = {}
}
```

### outputs.tf

```hcl
# Generated outputs

output "vm_public_ip" {
  description = "Public IP address of the application VM"
  value       = module.app_vm.public_ip_address
}

output "database_fqdn" {
  description = "Fully qualified domain name of PostgreSQL server"
  value       = module.database.fqdn
  sensitive   = true
}

output "connection_string" {
  description = "Application connection string"
  value       = "https://${module.app_vm.public_ip_address}"
}
```

### providers.tf

```hcl
# Provider configuration

provider "azurerm" {
  features {}

  subscription_id = var.azure_subscription_id
  tenant_id       = var.azure_tenant_id

  # Credentials injected by CaaS platform via EntraID
}
```

### backend.tf

```hcl
# State backend configuration

terraform {
  backend "azurerm" {
    resource_group_name  = "rg-caas-tfstate"
    storage_account_name = "caastfstate"
    container_name       = "tfstate"
    key                  = "deployments/myapp-prod-eastus2/terraform.tfstate"
  }
}
```

---

## Module Library

Reusable Terraform modules for each primitive type and provider.

### Module Structure

```
modules/azure/compute/vm/
├── main.tf           # VM resource + dependencies
├── variables.tf      # Module inputs
├── outputs.tf        # Module outputs
├── README.md         # Documentation
└── examples/         # Usage examples
```

### Example Module: Azure VM

**modules/azure/compute/vm/main.tf**:
```hcl
resource "azurerm_network_interface" "main" {
  name                = "${var.name}-nic"
  location            = var.location
  resource_group_name = var.resource_group_name

  ip_configuration {
    name                          = "internal"
    subnet_id                     = var.subnet_id
    private_ip_address_allocation = "Dynamic"
    public_ip_address_id          = var.enable_public_ip ? azurerm_public_ip.main[0].id : null
  }
}

resource "azurerm_public_ip" "main" {
  count               = var.enable_public_ip ? 1 : 0
  name                = "${var.name}-pip"
  location            = var.location
  resource_group_name = var.resource_group_name
  allocation_method   = "Static"
  sku                 = "Standard"
}

resource "azurerm_linux_virtual_machine" "main" {
  name                = var.name
  location            = var.location
  resource_group_name = var.resource_group_name
  size                = var.vm_size

  network_interface_ids = [
    azurerm_network_interface.main.id,
  ]

  admin_username = var.admin_username

  admin_ssh_key {
    username   = var.admin_username
    public_key = var.ssh_public_key
  }

  os_disk {
    caching              = "ReadWrite"
    storage_account_type = var.os_disk_type
    disk_size_gb         = var.os_disk_size_gb
  }

  source_image_reference {
    publisher = var.image_publisher
    offer     = var.image_offer
    sku       = var.image_sku
    version   = var.image_version
  }

  dynamic "custom_data" {
    for_each = var.startup_script != null ? [1] : []
    content {
      custom_data = base64encode(var.startup_script)
    }
  }

  tags = var.tags
}
```

**modules/azure/compute/vm/variables.tf**:
```hcl
variable "name" {
  description = "Name of the virtual machine"
  type        = string
}

variable "location" {
  description = "Azure region"
  type        = string
}

variable "resource_group_name" {
  description = "Resource group name"
  type        = string
}

variable "vm_size" {
  description = "VM size (SKU)"
  type        = string
}

variable "subnet_id" {
  description = "Subnet ID for VM network interface"
  type        = string
}

variable "admin_username" {
  description = "Administrator username"
  type        = string
  default     = "adminuser"
}

variable "ssh_public_key" {
  description = "SSH public key for authentication"
  type        = string
  sensitive   = true
}

variable "startup_script" {
  description = "Optional startup script (cloud-init)"
  type        = string
  default     = null
}

variable "enable_public_ip" {
  description = "Enable public IP address"
  type        = bool
  default     = false
}

variable "os_disk_type" {
  description = "OS disk storage account type"
  type        = string
  default     = "Premium_LRS"
}

variable "os_disk_size_gb" {
  description = "OS disk size in GB"
  type        = number
  default     = 128
}

variable "image_publisher" {
  description = "OS image publisher"
  type        = string
  default     = "Canonical"
}

variable "image_offer" {
  description = "OS image offer"
  type        = string
  default     = "0001-com-ubuntu-server-jammy"
}

variable "image_sku" {
  description = "OS image SKU"
  type        = string
  default     = "22_04-lts-gen2"
}

variable "image_version" {
  description = "OS image version"
  type        = string
  default     = "latest"
}

variable "tags" {
  description = "Tags to apply to resources"
  type        = map(string)
  default     = {}
}
```

**modules/azure/compute/vm/outputs.tf**:
```hcl
output "id" {
  description = "VM resource ID"
  value       = azurerm_linux_virtual_machine.main.id
}

output "name" {
  description = "VM name"
  value       = azurerm_linux_virtual_machine.main.name
}

output "private_ip_address" {
  description = "Private IP address"
  value       = azurerm_network_interface.main.private_ip_address
}

output "public_ip_address" {
  description = "Public IP address (if enabled)"
  value       = var.enable_public_ip ? azurerm_public_ip.main[0].ip_address : null
}

output "network_interface_id" {
  description = "Network interface ID"
  value       = azurerm_network_interface.main.id
}
```

---

## Credential Injection

Sensitive values (credentials, secrets) are not stored in generated Terraform.

### Approach: Variable Placeholders + Runtime Injection

1. **Generated Terraform references variables**:
```hcl
variable "database_password" {
  type      = string
  sensitive = true
}

resource "azurerm_postgresql_flexible_server" "main" {
  administrator_password = var.database_password
}
```

2. **CaaS platform injects at runtime**:
```bash
# Platform retrieves password from vault
export TF_VAR_database_password=$(fetch_from_vault "deployments/myapp/db_password")

# Run Terraform
terraform apply
```

3. **For EntraID/provider auth**:
```hcl
provider "azurerm" {
  features {}

  # Platform sets these via environment variables:
  # ARM_CLIENT_ID, ARM_CLIENT_SECRET, ARM_TENANT_ID, ARM_SUBSCRIPTION_ID
  # OR uses managed identity when running in Azure
}
```

---

## Testing Generated Terraform

### Validation Pipeline

1. **Syntax check**: `terraform fmt -check`
2. **Validation**: `terraform validate`
3. **Plan**: `terraform plan` (dry-run)
4. **Security scan**: `tfsec .` or `checkov -d .`
5. **Cost estimate**: `infracost breakdown --path .`

### Unit Tests for Generator

```python
def test_compute_translation_azure():
    """Test compute primitive translates correctly to Azure"""
    primitive = {
        'name': 'test-vm',
        'size': 'medium',
        'os': 'linux',
        'burstable': False
    }

    result = translate_compute_primitive(primitive, 'azure', 'eastus2')

    assert result['type'] == 'azurerm_linux_virtual_machine'
    assert result['size'] == 'Standard_D4s_v5'
    assert result['location'] == 'eastus2'

def test_hcl_generation():
    """Test HCL generation produces valid syntax"""
    resources = {
        'azurerm_resource_group': {
            'main': {
                'name': 'test-rg',
                'location': 'eastus2'
            }
        }
    }

    hcl = generate_hcl(resources)

    # Parse and validate
    parsed = hcl2.loads(hcl)
    assert 'resource' in parsed
    assert 'azurerm_resource_group' in parsed['resource']
```

---

## Implementation Phases

### Phase 1: Core Generator
- Expression evaluator
- Azure translator
- Template-based HCL generation
- Single capability support

### Phase 2: Module Library
- Reusable Terraform modules
- Azure modules (compute, network, database, storage)
- Testing and documentation

### Phase 3: Multi-Provider
- GCP translator
- Kubernetes translator (Helm charts or K8s manifests)
- Provider selection integration

### Phase 4: Advanced Features
- Cost estimation integration
- Security scanning
- Drift detection
- Automated testing

---

## Open Questions

1. **State management**: Separate state per deployment, or shared state with workspaces?
2. **Module versioning**: How do we version and update modules without breaking deployments?
3. **Provider version pinning**: Lock to specific provider versions, or allow ranges?
4. **Terraform Cloud**: Integrate with Terraform Cloud/Enterprise for remote runs?
5. **Plan approval**: Should users approve Terraform plans before apply?
6. **Rollback**: How do we handle failed deployments and rollback?
