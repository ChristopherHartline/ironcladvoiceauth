# Azure Provider Adapter

Complete mapping specification for translating abstract CaaS primitives to Azure resources.

## Overview

The Azure adapter translates abstract primitives into Azure Resource Manager (ARM) resources using the Terraform `azurerm` provider.

**Provider**: `hashicorp/azurerm` v3.x+
**Authentication**: EntraID (Azure AD) with service principal or managed identity
**Primary Regions**: eastus2, westus2, centralus, northeurope, westeurope

---

## Compute Primitive → Azure VM

### Size Mappings

| Abstract Size | Standard VM | Burstable VM | vCPU | Memory | Disk IOPS | Monthly Cost* |
|---------------|-------------|--------------|------|--------|-----------|---------------|
| micro | Standard_B1s | Standard_B1s | 1 | 1 GB | 320 | ~$8 |
| small | Standard_D2s_v5 | Standard_B2s | 2 | 8 GB | 3200 | $70 / $30 |
| medium | Standard_D4s_v5 | Standard_B4ms | 4 | 16 GB | 6400 | $140 / $60 |
| large | Standard_D8s_v5 | Standard_B8ms | 8 | 32 GB | 12800 | $280 / $120 |
| xlarge | Standard_D16s_v5 | Standard_B16ms | 16 | 64 GB | 25600 | $560 / $240 |
| xxlarge | Standard_D32s_v5 | Standard_B20ms | 32 | 128 GB | 51200 | $1120 / $480 |

*Approximate US East 2 pricing (Linux, pay-as-you-go)

### GPU Mappings

| Abstract Tier | Azure VM Series | GPU Type | vCPU | GPU Memory | Use Case |
|---------------|-----------------|----------|------|------------|----------|
| standard | Standard_NC6s_v3 | Tesla V100 | 6 | 16 GB | ML training |
| high-memory | Standard_NC12s_v3 | Tesla V100 | 12 | 32 GB | Deep learning |
| inference | Standard_NC4as_T4_v3 | Tesla T4 | 4 | 16 GB | ML inference |

### OS Image Mappings

```python
AZURE_OS_IMAGES = {
    'linux': {
        'ubuntu-22.04': {
            'publisher': 'Canonical',
            'offer': '0001-com-ubuntu-server-jammy',
            'sku': '22_04-lts-gen2',
            'version': 'latest'
        },
        'ubuntu-20.04': {
            'publisher': 'Canonical',
            'offer': '0001-com-ubuntu-server-focal',
            'sku': '20_04-lts-gen2',
            'version': 'latest'
        },
        'rhel-9': {
            'publisher': 'RedHat',
            'offer': 'RHEL',
            'sku': '9-lvm-gen2',
            'version': 'latest'
        },
        'debian-11': {
            'publisher': 'Debian',
            'offer': 'debian-11',
            'sku': '11-gen2',
            'version': 'latest'
        }
    },
    'windows': {
        'server-2022': {
            'publisher': 'MicrosoftWindowsServer',
            'offer': 'WindowsServer',
            'sku': '2022-datacenter-g2',
            'version': 'latest'
        },
        'server-2019': {
            'publisher': 'MicrosoftWindowsServer',
            'offer': 'WindowsServer',
            'sku': '2019-datacenter-gensecond',
            'version': 'latest'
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
resource "azurerm_linux_virtual_machine" "app_server" {
  name                = "app-server"
  resource_group_name = azurerm_resource_group.main.name
  location            = azurerm_resource_group.main.location
  size                = "Standard_D4s_v5"

  admin_username = "adminuser"

  network_interface_ids = [
    azurerm_network_interface.app_server_nic.id,
  ]

  admin_ssh_key {
    username   = "adminuser"
    public_key = var.ssh_public_key
  }

  os_disk {
    caching              = "ReadWrite"
    storage_account_type = "Premium_LRS"
  }

  source_image_reference {
    publisher = "Canonical"
    offer     = "0001-com-ubuntu-server-jammy"
    sku       = "22_04-lts-gen2"
    version   = "latest"
  }
}

resource "azurerm_network_interface" "app_server_nic" {
  name                = "app-server-nic"
  location            = azurerm_resource_group.main.location
  resource_group_name = azurerm_resource_group.main.name

  ip_configuration {
    name                          = "internal"
    subnet_id                     = azurerm_subnet.app_subnet.id
    private_ip_address_allocation = "Dynamic"
  }
}
```

### Scaling Configuration

```python
AZURE_SCALING_CONFIG = {
    'vm_scale_set': 'azurerm_linux_virtual_machine_scale_set',
    'autoscale_profile': 'azurerm_monitor_autoscale_setting',
    'metrics': {
        'cpu': 'Percentage CPU',
        'memory': 'Available Memory Bytes',
        'network': 'Network In Total'
    }
}
```

---

## Storage Primitive → Azure Storage

### Block Storage (Managed Disks)

| Abstract Config | Azure SKU | IOPS | Throughput | Cost/GB/mo* |
|-----------------|-----------|------|------------|-------------|
| standard + local | Standard_LRS | 500 | 60 MB/s | $0.05 |
| standard + zone | StandardSSD_ZRS | 500 | 60 MB/s | $0.10 |
| premium + zone | Premium_LRS | 5000+ | 200+ MB/s | $0.15 |
| premium + region | Premium_ZRS | 5000+ | 200+ MB/s | $0.19 |

*Approximate pricing, varies by region

```hcl
# Abstract storage primitive
storage:
  name: "app-data"
  type: block
  size_gb: 128
  performance: premium
  redundancy: zone

# Translates to:
resource "azurerm_managed_disk" "app_data" {
  name                 = "app-data"
  location             = azurerm_resource_group.main.location
  resource_group_name  = azurerm_resource_group.main.name
  storage_account_type = "Premium_ZRS"
  create_option        = "Empty"
  disk_size_gb         = 128

  zone = "1"  # Zone-redundant
}

# Attachment to VM
resource "azurerm_virtual_machine_data_disk_attachment" "app_data_attach" {
  managed_disk_id    = azurerm_managed_disk.app_data.id
  virtual_machine_id = azurerm_linux_virtual_machine.app_server.id
  lun                = 0
  caching            = "ReadWrite"
}
```

### Object Storage (Blob Storage)

| Abstract Config | Account Tier | Access Tier | Replication | Cost/GB/mo* |
|-----------------|--------------|-------------|-------------|-------------|
| standard + local | Standard | Hot | LRS | $0.018 |
| standard + zone | Standard | Hot | ZRS | $0.022 |
| standard + region | Standard | Hot | GRS | $0.036 |
| standard + geo | Standard | Hot | GZRS | $0.044 |

```hcl
# Abstract storage primitive
storage:
  name: "app-objects"
  type: object
  size_gb: 1000
  performance: standard
  redundancy: zone
  public_access: false

# Translates to:
resource "azurerm_storage_account" "app_objects" {
  name                     = "appobjects${random_string.suffix.result}"
  resource_group_name      = azurerm_resource_group.main.name
  location                 = azurerm_resource_group.main.location
  account_tier             = "Standard"
  account_replication_type = "ZRS"

  blob_properties {
    versioning_enabled = true

    delete_retention_policy {
      days = 7
    }
  }

  network_rules {
    default_action = "Deny"
    ip_rules       = var.allowed_ip_ranges
    virtual_network_subnet_ids = [
      azurerm_subnet.app_subnet.id
    ]
  }
}

resource "azurerm_storage_container" "app_objects_container" {
  name                  = "data"
  storage_account_name  = azurerm_storage_account.app_objects.name
  container_access_type = "private"
}
```

### File Storage (Azure Files)

```hcl
# Abstract storage primitive
storage:
  name: "shared-files"
  type: file
  size_gb: 500
  performance: premium

# Translates to:
resource "azurerm_storage_account" "shared_files" {
  name                     = "sharedfiles${random_string.suffix.result}"
  resource_group_name      = azurerm_resource_group.main.name
  location                 = azurerm_resource_group.main.location
  account_tier             = "Premium"
  account_kind             = "FileStorage"
  account_replication_type = "LRS"
}

resource "azurerm_storage_share" "shared_files_share" {
  name                 = "data"
  storage_account_name = azurerm_storage_account.shared_files.name
  quota                = 500
  enabled_protocol     = "SMB"
}
```

---

## Database Primitive → Azure Database Services

### PostgreSQL

| Abstract Size | Azure SKU | vCores | Memory | Storage IOPS | Cost/mo* |
|---------------|-----------|--------|--------|--------------|----------|
| small | B_Standard_B2s | 2 | 4 GB | 640 | $60 |
| medium | GP_Standard_D4s_v3 | 4 | 16 GB | 2300 | $250 |
| large | GP_Standard_D8s_v3 | 8 | 32 GB | 5000 | $500 |
| xlarge | GP_Standard_D16s_v3 | 16 | 64 GB | 10000 | $1000 |

*Flexible Server pricing, approximate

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
resource "azurerm_postgresql_flexible_server" "app_db" {
  name                   = "app-db"
  resource_group_name    = azurerm_resource_group.main.name
  location               = azurerm_resource_group.main.location
  version                = "15"

  administrator_login    = "pgadmin"
  administrator_password = var.database_password

  sku_name               = "GP_Standard_D4s_v3"
  storage_mb             = 131072  # 128 GB

  zone                   = "1"

  high_availability {
    mode                      = "ZoneRedundant"
    standby_availability_zone = "2"
  }

  backup_retention_days = 14
  geo_redundant_backup_enabled = false
}

resource "azurerm_postgresql_flexible_server_database" "app_db_database" {
  name      = "application"
  server_id = azurerm_postgresql_flexible_server.app_db.id
  charset   = "UTF8"
  collation = "en_US.utf8"
}

resource "azurerm_postgresql_flexible_server_firewall_rule" "app_db_vnet" {
  name             = "allow-vnet"
  server_id        = azurerm_postgresql_flexible_server.app_db.id
  start_ip_address = cidrhost(azurerm_subnet.db_subnet.address_prefixes[0], 0)
  end_ip_address   = cidrhost(azurerm_subnet.db_subnet.address_prefixes[0], -1)
}
```

### MySQL

```python
AZURE_MYSQL_MAPPING = {
    'resource_type': 'azurerm_mysql_flexible_server',
    'versions': ['5.7', '8.0'],
    'sizes': {
        'small': 'B_Standard_B2s',
        'medium': 'GP_Standard_D4ds_v4',
        'large': 'GP_Standard_D8ds_v4',
        'xlarge': 'GP_Standard_D16ds_v4'
    }
}
```

### SQL Server (MSSQL)

```python
AZURE_MSSQL_MAPPING = {
    'resource_type': 'azurerm_mssql_server',
    'database_type': 'azurerm_mssql_database',
    'versions': ['12.0'],  # SQL Server version
    'tiers': {
        'small': {
            'tier': 'GeneralPurpose',
            'family': 'Gen5',
            'capacity': 2
        },
        'medium': {
            'tier': 'GeneralPurpose',
            'family': 'Gen5',
            'capacity': 4
        },
        'large': {
            'tier': 'GeneralPurpose',
            'family': 'Gen5',
            'capacity': 8
        }
    }
}
```

### Redis (Cache)

```hcl
# Abstract database primitive
database:
  name: "app-cache"
  engine: redis
  version: "6"
  size: small

# Translates to:
resource "azurerm_redis_cache" "app_cache" {
  name                = "app-cache"
  location            = azurerm_resource_group.main.location
  resource_group_name = azurerm_resource_group.main.name
  capacity            = 1
  family              = "C"
  sku_name            = "Standard"

  redis_version       = "6"

  redis_configuration {
    maxmemory_policy = "allkeys-lru"
  }

  patch_schedule {
    day_of_week    = "Sunday"
    start_hour_utc = 2
  }
}
```

---

## Network Primitive → Azure Networking

### Virtual Network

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
resource "azurerm_virtual_network" "main_network" {
  name                = "main-network"
  address_space       = ["10.0.0.0/16"]
  location            = azurerm_resource_group.main.location
  resource_group_name = azurerm_resource_group.main.name
}

resource "azurerm_subnet" "app_subnet" {
  name                 = "app-subnet"
  resource_group_name  = azurerm_resource_group.main.name
  virtual_network_name = azurerm_virtual_network.main_network.name
  address_prefixes     = ["10.0.1.0/24"]
}

resource "azurerm_subnet" "db_subnet" {
  name                 = "db-subnet"
  resource_group_name  = azurerm_resource_group.main.name
  virtual_network_name = azurerm_virtual_network.main_network.name
  address_prefixes     = ["10.0.2.0/24"]

  delegation {
    name = "postgres-delegation"

    service_delegation {
      name = "Microsoft.DBforPostgreSQL/flexibleServers"
      actions = [
        "Microsoft.Network/virtualNetworks/subnets/join/action",
      ]
    }
  }
}
```

### Network Security Groups (Firewall Rules)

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
resource "azurerm_network_security_group" "app_subnet_nsg" {
  name                = "app-subnet-nsg"
  location            = azurerm_resource_group.main.location
  resource_group_name = azurerm_resource_group.main.name
}

resource "azurerm_network_security_rule" "allow_https" {
  name                        = "allow-https"
  priority                    = 100
  direction                   = "Inbound"
  access                      = "Allow"
  protocol                    = "Tcp"
  source_port_range           = "*"
  destination_port_range      = "443"
  source_address_prefix       = "Internet"
  destination_address_prefix  = "10.0.1.0/24"
  resource_group_name         = azurerm_resource_group.main.name
  network_security_group_name = azurerm_network_security_group.app_subnet_nsg.name
}

resource "azurerm_subnet_network_security_group_association" "app_subnet" {
  subnet_id                 = azurerm_subnet.app_subnet.id
  network_security_group_id = azurerm_network_security_group.app_subnet_nsg.id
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

# Translates to:
resource "azurerm_public_ip" "lb_public_ip" {
  name                = "lb-public-ip"
  location            = azurerm_resource_group.main.location
  resource_group_name = azurerm_resource_group.main.name
  allocation_method   = "Static"
  sku                 = "Standard"
}

resource "azurerm_lb" "main" {
  name                = "main-lb"
  location            = azurerm_resource_group.main.location
  resource_group_name = azurerm_resource_group.main.name
  sku                 = "Standard"

  frontend_ip_configuration {
    name                 = "PublicIPAddress"
    public_ip_address_id = azurerm_public_ip.lb_public_ip.id
  }
}

resource "azurerm_lb_backend_address_pool" "main" {
  loadbalancer_id = azurerm_lb.main.id
  name            = "BackEndAddressPool"
}

resource "azurerm_lb_probe" "https" {
  loadbalancer_id = azurerm_lb.main.id
  name            = "https-probe"
  protocol        = "Https"
  port            = 8080
  request_path    = "/health"
}

resource "azurerm_lb_rule" "https" {
  loadbalancer_id                = azurerm_lb.main.id
  name                           = "https-rule"
  protocol                       = "Tcp"
  frontend_port                  = 443
  backend_port                   = 8080
  frontend_ip_configuration_name = "PublicIPAddress"
  backend_address_pool_ids       = [azurerm_lb_backend_address_pool.main.id]
  probe_id                       = azurerm_lb_probe.https.id
}
```

---

## Special Considerations

### Regional Availability

Some resources have limited regional availability:

```python
AZURE_REGIONAL_RESTRICTIONS = {
    'Standard_B1s': ['all'],  # Available in all regions
    'Standard_NC6s_v3': [  # GPU VMs limited
        'eastus', 'westus2', 'northeurope', 'southeastasia'
    ],
    'Premium_ZRS': [  # Zone-redundant storage
        'eastus', 'eastus2', 'westus2', 'westeurope', 'northeurope'
    ]
}
```

### Quotas and Limits

| Resource Type | Default Limit | Request Increase |
|---------------|---------------|------------------|
| Total vCPUs per region | 20 | Via Azure Portal |
| B-series vCPUs | 10 | Via Azure Portal |
| Standard Storage Accounts | 250 | Via Support |
| Premium Storage Accounts | 250 | Via Support |

### Naming Conventions

Azure resource naming restrictions:

```python
AZURE_NAMING_RULES = {
    'resource_group': {
        'max_length': 90,
        'pattern': r'^[a-zA-Z0-9-_()\.]+$',
        'no_trailing': ['-', '_', '.']
    },
    'virtual_machine': {
        'max_length': 64,
        'pattern': r'^[a-zA-Z0-9-]+$'
    },
    'storage_account': {
        'max_length': 24,
        'pattern': r'^[a-z0-9]+$',  # Lowercase letters and numbers only
        'globally_unique': True
    },
    'database_server': {
        'max_length': 63,
        'pattern': r'^[a-z0-9-]+$',
        'globally_unique': True
    }
}
```

### Cost Optimization

```python
AZURE_COST_OPTIMIZATIONS = {
    'reserved_instances': {
        '1_year': 0.40,  # 40% discount
        '3_year': 0.60   # 60% discount
    },
    'spot_instances': {
        'discount': 0.90,  # Up to 90% discount
        'eviction_risk': 'high'
    },
    'burstable_vms': {
        'use_case': 'dev/test, low-traffic apps',
        'savings': 0.50  # ~50% cost of standard VMs
    }
}
```

---

## Outputs

Each Azure resource exposes standardized outputs for cross-referencing:

```python
AZURE_RESOURCE_OUTPUTS = {
    'compute': {
        'id': 'resource_id',
        'name': 'name',
        'private_ip': 'private_ip_address',
        'public_ip': 'public_ip_address',
        'fqdn': 'fqdn'
    },
    'storage_block': {
        'id': 'managed_disk_id',
        'name': 'name'
    },
    'storage_object': {
        'id': 'storage_account_id',
        'name': 'storage_account_name',
        'primary_blob_endpoint': 'primary_blob_endpoint',
        'primary_connection_string': 'primary_connection_string'
    },
    'database_postgres': {
        'id': 'server_id',
        'fqdn': 'fqdn',
        'name': 'name'
    },
    'network': {
        'id': 'vnet_id',
        'name': 'name',
        'subnet_ids': 'subnet_ids'
    }
}
```

---

## Complete Example

Full translation of a capability to Azure resources:

```yaml
# Input: Web Application capability
capability:
  primitives:
    network:
      - name: main-network
        cidr: "10.0.0.0/16"

    compute:
      - name: app-vm
        size: medium
        os: linux
        network: main-network

    database:
      - name: app-db
        engine: postgres
        version: "15"
        size: medium
        network: main-network
```

Generates Azure Terraform with:
- Resource Group
- Virtual Network + Subnet
- Network Security Group
- Network Interface
- Linux Virtual Machine (Standard_D4s_v5)
- PostgreSQL Flexible Server (GP_Standard_D4s_v3)
- Firewall Rules
- All cross-references resolved

Total estimated cost: ~$400-500/month

---

## Next Steps

1. Implement translation functions in Python
2. Create Terraform module library for Azure resources
3. Build validation logic for regional restrictions
4. Integrate with availability checker tool
5. Add cost estimation API integration
