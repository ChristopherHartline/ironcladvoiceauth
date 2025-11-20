# Cloud Resource Availability Tools

Utilities for querying cloud providers to check resource availability before deployment.

## Overview

These tools help answer critical questions:
- Is this VM SKU available in the target region?
- Which zones have capacity for this machine type?
- What are the actual specs (vCPU, memory) for this resource?
- Are there any restrictions or deprecations?

## Tools

### 1. Azure Availability Checker (`azure_availability.py`)

Query Azure for VM SKU availability across regions.

**Prerequisites:**
```bash
pip install azure-identity azure-mgmt-compute azure-mgmt-resource

# Authenticate with Azure CLI
az login
```

**Examples:**

```bash
# Check if B-series (burstable) is available in East US 2
python azure_availability.py --family Bsv2 --region eastus2

# Check specific D-series VM
python azure_availability.py --sku Standard_D4s_v5 --region westus2

# Find all regions where Standard_D8s_v5 is available
python azure_availability.py --sku Standard_D8s_v5 --all-regions

# List all D-series VMs across all regions (large output)
python azure_availability.py --family Dsv5 --all-regions

# Export to CSV for analysis
python azure_availability.py --family Dsv5 --region eastus --format csv > dseries_eastus.csv

# Export to JSON
python azure_availability.py --sku Standard_B2s --all-regions --format json
```

**Output:**
```
Name                      vCPUs    Memory     Available    Restrictions
----------------------------------------------------------------------------------
Standard_D2s_v5           2        8.0GB      ✓ Yes        -
Standard_D4s_v5           4        16.0GB     ✓ Yes        -
Standard_D8s_v5           8        32.0GB     ✓ Yes        -
Standard_B2s              2        4.0GB      ✗ No         Location restricted
```

### 2. GCP Availability Checker (`gcp_availability.py`)

Query GCP for machine type availability across regions and zones.

**Prerequisites:**
```bash
pip install google-cloud-compute

# Authenticate with gcloud
gcloud auth application-default login
gcloud config set project YOUR_PROJECT_ID
```

**Examples:**

```bash
# Check if n2-standard-4 is available in us-east1
python gcp_availability.py --machine-type n2-standard-4 --region us-east1

# Check all e2 types in a specific zone
python gcp_availability.py --family e2 --zone us-central1-a

# Find all regions where e2-medium is available
python gcp_availability.py --machine-type e2-medium --all-regions

# List all c2 (compute-optimized) types across all regions
python gcp_availability.py --family c2 --all-regions --show-zones

# Export to CSV
python gcp_availability.py --family n2 --region us-east1 --format csv > n2_useast1.csv
```

**Output:**
```
Name                      vCPUs    Memory       Status       Accelerators
-------------------------------------------------------------------------------------
e2-medium                 2        4.0GB        ✓ Available  -
n2-standard-2             2        8.0GB        ✓ Available  -
n2-standard-4             4        16.0GB       ✓ Available  -
n2-standard-8             8        32.0GB       ✓ Available  -
n1-standard-1             1        3.75GB       ✗ Deprecated -
```

## Integration with CaaS

These tools are designed to be integrated into the CaaS platform for:

1. **Pre-deployment validation**: Check if requested resources are available before generating Terraform
2. **Provider selection optimization**: Choose providers based on resource availability
3. **Fallback logic**: If primary SKU unavailable, select fallback
4. **Cost optimization**: Compare availability of spot/preemptible instances

### Example Integration Flow

```python
from azure_availability import AzureAvailabilityChecker
from gcp_availability import GCPAvailabilityChecker

# User requests "medium" compute (maps to 4 vCPU, 16GB)
target_region = "eastus2"

# Check Azure
azure_checker = AzureAvailabilityChecker()
azure_skus = azure_checker.check_sku_availability(
    region=target_region,
    sku_name="Standard_D4s_v5"
)

if not azure_skus or not azure_skus[0].available:
    # Fallback to D4s_v4
    azure_skus = azure_checker.check_sku_availability(
        region=target_region,
        sku_name="Standard_D4s_v4"
    )

# Check GCP equivalent
gcp_checker = GCPAvailabilityChecker()
gcp_types = gcp_checker.check_machine_type_in_region(
    region="us-east1",  # Closest to Azure eastus2
    machine_type_name="n2-standard-4"
)

# Compare and select provider
# ...
```

## Common Use Cases

### Use Case 1: Validate Resource Bundle Availability

Before deploying the "Web Application (Standard)" bundle, check all required resources:

```bash
# Azure
python azure_availability.py --sku Standard_D4s_v5 --region eastus2 --format json > azure_check.json

# GCP
python gcp_availability.py --machine-type n2-standard-4 --region us-east1 --format json > gcp_check.json

# Parse and validate both available
```

### Use Case 2: Find Best Region for Deployment

Find regions where all required resources are available:

```bash
# Check B-series availability across all Azure regions
python azure_availability.py --family Bsv2 --all-regions --format csv | grep "Yes"

# Check e2 availability across all GCP regions
python gcp_availability.py --family e2 --all-regions --format csv | grep "Available"
```

### Use Case 3: Capacity Planning

Generate reports on available resources for capacity planning:

```bash
# Get all D-series in production regions
for region in eastus2 westus2 centralus; do
    echo "=== $region ==="
    python azure_availability.py --family Dsv5 --region $region
done
```

### Use Case 4: Continuous Availability Monitoring

Run periodic checks to detect when SKUs become unavailable:

```bash
#!/bin/bash
# check_availability.sh

DATE=$(date +%Y%m%d)

# Check critical SKUs
python azure_availability.py --sku Standard_D4s_v5 --all-regions --format json > "reports/azure_d4sv5_$DATE.json"
python azure_availability.py --sku Standard_B2s --all-regions --format json > "reports/azure_b2s_$DATE.json"
python gcp_availability.py --machine-type n2-standard-4 --all-regions --format json > "reports/gcp_n2std4_$DATE.json"

# Compare with previous day and alert on changes
```

## Output Formats

### Table (default)
Human-readable table format for terminal viewing.

### JSON
Structured data for programmatic processing and integration.

```json
{
  "eastus2": [
    {
      "name": "Standard_D4s_v5",
      "region": "eastus2",
      "tier": "Standard",
      "vcpus": 4,
      "memory_gb": 16.0,
      "available": true,
      "restrictions": []
    }
  ]
}
```

### CSV
Spreadsheet-compatible format for analysis in Excel/Google Sheets.

```csv
Name,Region,Tier,vCPUs,MemoryGB,Available,Restrictions
Standard_D4s_v5,eastus2,Standard,4,16.0,true,
Standard_D8s_v5,eastus2,Standard,8,32.0,true,
```

## Error Handling

Both tools handle common error scenarios:

- **Authentication failure**: Clear message directing to `az login` or `gcloud auth`
- **No subscription/project**: Prompts to configure
- **API rate limits**: Retry with exponential backoff (future enhancement)
- **Invalid region**: Returns empty results with warning
- **Network errors**: Reports error and continues with remaining regions

## Future Enhancements

1. **Quota checking**: Not just availability, but remaining quota
2. **Pricing data**: Include cost per hour for each resource
3. **Spot/preemptible availability**: Check availability of discounted instances
4. **Caching**: Cache results for X minutes to avoid repeated API calls
5. **Kubernetes checking**: Query K8s clusters for available resources
6. **Comparison mode**: Side-by-side comparison of Azure vs GCP
7. **Alert mode**: Watch for changes and send notifications

## Contributing

When adding new cloud providers:

1. Create `<provider>_availability.py` following the same pattern
2. Use dataclasses for resource info
3. Support `--region`, `--all-regions`, and `--format` arguments
4. Include error handling and authentication guidance
5. Add examples to this README

## Testing

```bash
# Test Azure checker (requires Azure auth)
python azure_availability.py --region eastus2 --sku Standard_D2s_v5

# Test GCP checker (requires GCP auth)
python gcp_availability.py --zone us-central1-a --machine-type e2-medium

# Validate JSON output is parseable
python azure_availability.py --region eastus2 --sku Standard_D2s_v5 --format json | jq .
```
