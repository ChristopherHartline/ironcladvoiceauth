#!/usr/bin/env python3
"""
Azure Resource Availability Checker

Queries Azure for VM SKU availability across regions.
Useful for determining which VM sizes are available before deploying capabilities.

Requirements:
    pip install azure-identity azure-mgmt-compute azure-mgmt-resource

Usage:
    # Check specific SKU in a region
    python azure_availability.py --sku Standard_D4s_v5 --region eastus2

    # Check all D-series in a region
    python azure_availability.py --family Dsv5 --region eastus2

    # Check B-series availability across all regions
    python azure_availability.py --family Bsv2 --all-regions

    # List all available VM sizes in a region
    python azure_availability.py --region westus2 --list-all
"""

import argparse
import json
import sys
from typing import List, Dict, Optional
from dataclasses import dataclass, asdict

try:
    from azure.identity import DefaultAzureCredential, AzureCliCredential
    from azure.mgmt.compute import ComputeManagementClient
    from azure.mgmt.resource import SubscriptionClient
    from azure.core.exceptions import AzureError
except ImportError:
    print("Error: Azure SDK not installed. Run: pip install azure-identity azure-mgmt-compute azure-mgmt-resource")
    sys.exit(1)


@dataclass
class VMSKUInfo:
    """Information about a VM SKU"""
    name: str
    region: str
    tier: str
    size: str
    vcpus: Optional[int] = None
    memory_gb: Optional[float] = None
    available: bool = True
    restrictions: List[str] = None

    def __post_init__(self):
        if self.restrictions is None:
            self.restrictions = []


class AzureAvailabilityChecker:
    """Check Azure resource availability"""

    def __init__(self, subscription_id: Optional[str] = None):
        """
        Initialize Azure clients.

        Args:
            subscription_id: Azure subscription ID (uses default if not provided)
        """
        try:
            # Try CLI credentials first (most common for local dev)
            self.credential = AzureCliCredential()
        except Exception:
            # Fall back to default credential chain
            self.credential = DefaultAzureCredential()

        # Get subscription ID if not provided
        if not subscription_id:
            sub_client = SubscriptionClient(self.credential)
            subscriptions = list(sub_client.subscriptions.list())
            if not subscriptions:
                raise ValueError("No Azure subscriptions found")
            subscription_id = subscriptions[0].subscription_id
            print(f"Using subscription: {subscription_id}", file=sys.stderr)

        self.subscription_id = subscription_id
        self.compute_client = ComputeManagementClient(
            self.credential,
            subscription_id
        )

    def get_regions(self) -> List[str]:
        """Get list of all Azure regions for subscription"""
        try:
            sub_client = SubscriptionClient(self.credential)
            locations = sub_client.subscriptions.list_locations(self.subscription_id)
            return [loc.name for loc in locations]
        except AzureError as e:
            print(f"Error fetching regions: {e}", file=sys.stderr)
            return []

    def check_sku_availability(
        self,
        region: str,
        sku_name: Optional[str] = None,
        family: Optional[str] = None
    ) -> List[VMSKUInfo]:
        """
        Check VM SKU availability in a region.

        Args:
            region: Azure region name (e.g., 'eastus2')
            sku_name: Specific SKU name (e.g., 'Standard_D4s_v5')
            family: SKU family filter (e.g., 'Dsv5', 'Bsv2')

        Returns:
            List of VMSKUInfo objects
        """
        results = []

        try:
            # Get all VM SKUs in the region
            skus = self.compute_client.resource_skus.list(
                filter=f"location eq '{region}'"
            )

            for sku in skus:
                # Only process virtualMachines
                if sku.resource_type != "virtualMachines":
                    continue

                # Apply filters
                if sku_name and sku.name != sku_name:
                    continue

                if family and not sku.name.startswith(f"Standard_{family}"):
                    continue

                # Extract capabilities
                vcpus = None
                memory_gb = None
                for capability in sku.capabilities or []:
                    if capability.name == "vCPUs":
                        vcpus = int(capability.value)
                    elif capability.name == "MemoryGB":
                        memory_gb = float(capability.value)

                # Check restrictions
                restrictions = []
                available = True
                if sku.restrictions:
                    for restriction in sku.restrictions:
                        if restriction.type == "Location":
                            available = False
                            restrictions.append("Location restricted")
                        elif restriction.type == "Zone":
                            restrictions.append(f"Zone restricted: {restriction.restriction_info.zones}")

                results.append(VMSKUInfo(
                    name=sku.name,
                    region=region,
                    tier=sku.tier or "Standard",
                    size=sku.size or "Unknown",
                    vcpus=vcpus,
                    memory_gb=memory_gb,
                    available=available,
                    restrictions=restrictions
                ))

        except AzureError as e:
            print(f"Error checking SKU availability: {e}", file=sys.stderr)

        return results

    def check_sku_across_regions(
        self,
        sku_name: Optional[str] = None,
        family: Optional[str] = None,
        regions: Optional[List[str]] = None
    ) -> Dict[str, List[VMSKUInfo]]:
        """
        Check SKU availability across multiple regions.

        Args:
            sku_name: Specific SKU name
            family: SKU family filter
            regions: List of regions (uses all if not provided)

        Returns:
            Dictionary mapping region -> list of SKU info
        """
        if regions is None:
            regions = self.get_regions()

        results = {}
        for region in regions:
            skus = self.check_sku_availability(region, sku_name, family)
            if skus:
                results[region] = skus

        return results


def format_output(data, output_format: str = "table"):
    """Format output for display"""
    if output_format == "json":
        # Convert dataclasses to dicts
        if isinstance(data, dict):
            output = {
                region: [asdict(sku) for sku in skus]
                for region, skus in data.items()
            }
        elif isinstance(data, list):
            output = [asdict(sku) for sku in data]
        else:
            output = data
        print(json.dumps(output, indent=2))

    elif output_format == "table":
        if isinstance(data, dict):
            # Multi-region output
            for region, skus in data.items():
                print(f"\n{'='*80}")
                print(f"Region: {region}")
                print('='*80)
                _print_table(skus)
        elif isinstance(data, list):
            _print_table(data)

    elif output_format == "csv":
        if isinstance(data, dict):
            # Flatten to list
            all_skus = []
            for region, skus in data.items():
                all_skus.extend(skus)
            data = all_skus

        if data:
            # Print header
            print("Name,Region,Tier,vCPUs,MemoryGB,Available,Restrictions")
            for sku in data:
                restrictions = ';'.join(sku.restrictions) if sku.restrictions else ''
                print(f"{sku.name},{sku.region},{sku.tier},{sku.vcpus},{sku.memory_gb},{sku.available},{restrictions}")


def _print_table(skus: List[VMSKUInfo]):
    """Print SKUs in table format"""
    if not skus:
        print("No SKUs found")
        return

    # Print header
    print(f"{'Name':<25} {'vCPUs':<8} {'Memory':<10} {'Available':<12} {'Restrictions':<30}")
    print('-' * 90)

    # Print rows
    for sku in skus:
        vcpus = str(sku.vcpus) if sku.vcpus else "?"
        memory = f"{sku.memory_gb}GB" if sku.memory_gb else "?"
        available = "✓ Yes" if sku.available else "✗ No"
        restrictions = ', '.join(sku.restrictions[:2]) if sku.restrictions else "-"

        print(f"{sku.name:<25} {vcpus:<8} {memory:<10} {available:<12} {restrictions:<30}")


def main():
    parser = argparse.ArgumentParser(
        description="Check Azure VM SKU availability across regions",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=__doc__
    )

    parser.add_argument(
        '--subscription-id',
        help='Azure subscription ID (uses default if not provided)'
    )

    parser.add_argument(
        '--region',
        help='Azure region to check (e.g., eastus2, westus2)'
    )

    parser.add_argument(
        '--sku',
        help='Specific VM SKU name (e.g., Standard_D4s_v5)'
    )

    parser.add_argument(
        '--family',
        help='VM family filter (e.g., Dsv5, Bsv2, Fsv2)'
    )

    parser.add_argument(
        '--all-regions',
        action='store_true',
        help='Check across all regions'
    )

    parser.add_argument(
        '--list-all',
        action='store_true',
        help='List all available VM SKUs (warning: large output)'
    )

    parser.add_argument(
        '--format',
        choices=['table', 'json', 'csv'],
        default='table',
        help='Output format'
    )

    args = parser.parse_args()

    # Validate arguments
    if not args.region and not args.all_regions:
        parser.error("Must specify either --region or --all-regions")

    if args.sku and args.family:
        parser.error("Cannot specify both --sku and --family")

    try:
        # Initialize checker
        checker = AzureAvailabilityChecker(args.subscription_id)

        # Execute query
        if args.all_regions:
            results = checker.check_sku_across_regions(
                sku_name=args.sku,
                family=args.family
            )
        else:
            results = checker.check_sku_availability(
                region=args.region,
                sku_name=args.sku,
                family=args.family
            )

        # Format and display
        format_output(results, args.format)

    except Exception as e:
        print(f"Error: {e}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
