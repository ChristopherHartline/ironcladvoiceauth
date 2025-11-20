#!/usr/bin/env python3
"""
GCP Resource Availability Checker

Queries GCP for machine type availability across regions and zones.
Useful for determining which machine types are available before deploying capabilities.

Requirements:
    pip install google-cloud-compute

Usage:
    # Check specific machine type in a region
    python gcp_availability.py --machine-type n2-standard-4 --region us-east1

    # Check all n2 types in a region
    python gcp_availability.py --family n2 --region us-east1

    # Check e2-standard-4 availability across all regions
    python gcp_availability.py --machine-type e2-standard-4 --all-regions

    # List all available machine types in a zone
    python gcp_availability.py --zone us-central1-a --list-all
"""

import argparse
import json
import sys
from typing import List, Dict, Optional
from dataclasses import dataclass, asdict
import re

try:
    from google.cloud import compute_v1
    from google.api_core import exceptions as google_exceptions
except ImportError:
    print("Error: GCP SDK not installed. Run: pip install google-cloud-compute")
    sys.exit(1)


@dataclass
class MachineTypeInfo:
    """Information about a GCP machine type"""
    name: str
    zone: str
    region: str
    vcpus: Optional[int] = None
    memory_mb: Optional[int] = None
    memory_gb: Optional[float] = None
    available: bool = True
    deprecated: bool = False
    accelerators_supported: List[str] = None

    def __post_init__(self):
        if self.accelerators_supported is None:
            self.accelerators_supported = []
        if self.memory_mb and not self.memory_gb:
            self.memory_gb = round(self.memory_mb / 1024, 2)


class GCPAvailabilityChecker:
    """Check GCP resource availability"""

    def __init__(self, project_id: Optional[str] = None):
        """
        Initialize GCP clients.

        Args:
            project_id: GCP project ID (uses default from gcloud if not provided)
        """
        self.project_id = project_id
        if not self.project_id:
            # Try to get from environment or gcloud config
            import subprocess
            try:
                result = subprocess.run(
                    ['gcloud', 'config', 'get-value', 'project'],
                    capture_output=True,
                    text=True,
                    check=True
                )
                self.project_id = result.stdout.strip()
                print(f"Using project: {self.project_id}", file=sys.stderr)
            except (subprocess.CalledProcessError, FileNotFoundError):
                print("Error: Could not determine GCP project. Set with --project-id or 'gcloud config set project PROJECT_ID'", file=sys.stderr)
                sys.exit(1)

        self.zones_client = compute_v1.ZonesClient()
        self.regions_client = compute_v1.RegionsClient()
        self.machine_types_client = compute_v1.MachineTypesClient()

    def get_regions(self) -> List[str]:
        """Get list of all GCP regions"""
        try:
            request = compute_v1.ListRegionsRequest(project=self.project_id)
            regions = self.regions_client.list(request=request)
            return [region.name for region in regions]
        except google_exceptions.GoogleAPIError as e:
            print(f"Error fetching regions: {e}", file=sys.stderr)
            return []

    def get_zones_in_region(self, region: str) -> List[str]:
        """Get all zones in a specific region"""
        try:
            request = compute_v1.ListZonesRequest(project=self.project_id)
            zones = self.zones_client.list(request=request)
            return [zone.name for zone in zones if zone.name.startswith(region)]
        except google_exceptions.GoogleAPIError as e:
            print(f"Error fetching zones: {e}", file=sys.stderr)
            return []

    def check_machine_type_availability(
        self,
        zone: str,
        machine_type_name: Optional[str] = None,
        family: Optional[str] = None
    ) -> List[MachineTypeInfo]:
        """
        Check machine type availability in a zone.

        Args:
            zone: GCP zone name (e.g., 'us-east1-a')
            machine_type_name: Specific machine type (e.g., 'n2-standard-4')
            family: Machine family filter (e.g., 'n2', 'e2', 'c2')

        Returns:
            List of MachineTypeInfo objects
        """
        results = []
        region = self._zone_to_region(zone)

        try:
            request = compute_v1.ListMachineTypesRequest(
                project=self.project_id,
                zone=zone
            )
            machine_types = self.machine_types_client.list(request=request)

            for mt in machine_types:
                # Apply filters
                if machine_type_name and mt.name != machine_type_name:
                    continue

                if family and not mt.name.startswith(f"{family}-"):
                    continue

                # Extract accelerator info
                accelerators = []
                if hasattr(mt, 'accelerators') and mt.accelerators:
                    accelerators = [acc.guest_accelerator_type for acc in mt.accelerators]

                # Check if deprecated
                deprecated = False
                if hasattr(mt, 'deprecated') and mt.deprecated:
                    deprecated = True

                results.append(MachineTypeInfo(
                    name=mt.name,
                    zone=zone,
                    region=region,
                    vcpus=mt.guest_cpus if hasattr(mt, 'guest_cpus') else None,
                    memory_mb=mt.memory_mb if hasattr(mt, 'memory_mb') else None,
                    available=not deprecated,
                    deprecated=deprecated,
                    accelerators_supported=accelerators
                ))

        except google_exceptions.GoogleAPIError as e:
            print(f"Error checking machine types in {zone}: {e}", file=sys.stderr)

        return results

    def check_machine_type_in_region(
        self,
        region: str,
        machine_type_name: Optional[str] = None,
        family: Optional[str] = None
    ) -> Dict[str, List[MachineTypeInfo]]:
        """
        Check machine type availability across all zones in a region.

        Args:
            region: GCP region name (e.g., 'us-east1')
            machine_type_name: Specific machine type
            family: Machine family filter

        Returns:
            Dictionary mapping zone -> list of machine type info
        """
        zones = self.get_zones_in_region(region)
        results = {}

        for zone in zones:
            machine_types = self.check_machine_type_availability(
                zone,
                machine_type_name,
                family
            )
            if machine_types:
                results[zone] = machine_types

        return results

    def check_machine_type_across_regions(
        self,
        machine_type_name: Optional[str] = None,
        family: Optional[str] = None,
        regions: Optional[List[str]] = None
    ) -> Dict[str, Dict[str, List[MachineTypeInfo]]]:
        """
        Check machine type availability across multiple regions.

        Args:
            machine_type_name: Specific machine type
            family: Machine family filter
            regions: List of regions (uses all if not provided)

        Returns:
            Dictionary mapping region -> zone -> list of machine type info
        """
        if regions is None:
            regions = self.get_regions()

        results = {}
        for region in regions:
            zone_results = self.check_machine_type_in_region(
                region,
                machine_type_name,
                family
            )
            if zone_results:
                results[region] = zone_results

        return results

    @staticmethod
    def _zone_to_region(zone: str) -> str:
        """Convert zone to region (e.g., us-east1-a -> us-east1)"""
        return '-'.join(zone.split('-')[:-1])


def format_output(data, output_format: str = "table", show_zones: bool = False):
    """Format output for display"""
    if output_format == "json":
        # Convert dataclasses to dicts
        if isinstance(data, dict):
            output = {}
            for key, value in data.items():
                if isinstance(value, dict):
                    output[key] = {
                        k: [asdict(mt) for mt in v]
                        for k, v in value.items()
                    }
                elif isinstance(value, list):
                    output[key] = [asdict(mt) for mt in value]
                else:
                    output[key] = value
        elif isinstance(data, list):
            output = [asdict(mt) for mt in data]
        else:
            output = data
        print(json.dumps(output, indent=2))

    elif output_format == "table":
        if isinstance(data, dict):
            # Check if nested (regions->zones->machines)
            first_value = next(iter(data.values()))
            if isinstance(first_value, dict):
                # Multi-region output
                for region, zone_data in data.items():
                    print(f"\n{'='*80}")
                    print(f"Region: {region}")
                    print('='*80)
                    for zone, machines in zone_data.items():
                        if show_zones:
                            print(f"\n  Zone: {zone}")
                            print(f"  {'-'*76}")
                        _print_table(machines, indent="  " if show_zones else "")
            else:
                # Single region, multiple zones
                for zone, machines in data.items():
                    if show_zones:
                        print(f"\nZone: {zone}")
                        print('-'*80)
                    _print_table(machines)
        elif isinstance(data, list):
            _print_table(data)

    elif output_format == "csv":
        # Flatten to list
        all_machines = []
        if isinstance(data, dict):
            for key, value in data.items():
                if isinstance(value, dict):
                    for zone_machines in value.values():
                        all_machines.extend(zone_machines)
                elif isinstance(value, list):
                    all_machines.extend(value)
        elif isinstance(data, list):
            all_machines = data

        if all_machines:
            # Print header
            print("Name,Zone,Region,vCPUs,MemoryGB,Available,Deprecated,Accelerators")
            for mt in all_machines:
                accel = ';'.join(mt.accelerators_supported) if mt.accelerators_supported else ''
                print(f"{mt.name},{mt.zone},{mt.region},{mt.vcpus},{mt.memory_gb},{mt.available},{mt.deprecated},{accel}")


def _print_table(machine_types: List[MachineTypeInfo], indent: str = ""):
    """Print machine types in table format"""
    if not machine_types:
        print(f"{indent}No machine types found")
        return

    # Print header
    print(f"{indent}{'Name':<25} {'vCPUs':<8} {'Memory':<12} {'Status':<12} {'Accelerators':<25}")
    print(f"{indent}{'-' * 85}")

    # Print rows
    for mt in machine_types:
        vcpus = str(mt.vcpus) if mt.vcpus else "?"
        memory = f"{mt.memory_gb}GB" if mt.memory_gb else "?"

        if mt.deprecated:
            status = "✗ Deprecated"
        elif mt.available:
            status = "✓ Available"
        else:
            status = "? Unknown"

        accelerators = ', '.join(mt.accelerators_supported[:2]) if mt.accelerators_supported else "-"

        print(f"{indent}{mt.name:<25} {vcpus:<8} {memory:<12} {status:<12} {accelerators:<25}")


def main():
    parser = argparse.ArgumentParser(
        description="Check GCP machine type availability across regions and zones",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=__doc__
    )

    parser.add_argument(
        '--project-id',
        help='GCP project ID (uses gcloud default if not provided)'
    )

    parser.add_argument(
        '--region',
        help='GCP region to check (e.g., us-east1, europe-west1)'
    )

    parser.add_argument(
        '--zone',
        help='GCP zone to check (e.g., us-east1-a)'
    )

    parser.add_argument(
        '--machine-type',
        help='Specific machine type name (e.g., n2-standard-4)'
    )

    parser.add_argument(
        '--family',
        help='Machine type family filter (e.g., n2, e2, c2)'
    )

    parser.add_argument(
        '--all-regions',
        action='store_true',
        help='Check across all regions'
    )

    parser.add_argument(
        '--list-all',
        action='store_true',
        help='List all available machine types (warning: large output)'
    )

    parser.add_argument(
        '--show-zones',
        action='store_true',
        help='Show zone-level details in output'
    )

    parser.add_argument(
        '--format',
        choices=['table', 'json', 'csv'],
        default='table',
        help='Output format'
    )

    args = parser.parse_args()

    # Validate arguments
    if not args.zone and not args.region and not args.all_regions:
        parser.error("Must specify one of: --zone, --region, or --all-regions")

    if args.machine_type and args.family:
        parser.error("Cannot specify both --machine-type and --family")

    try:
        # Initialize checker
        checker = GCPAvailabilityChecker(args.project_id)

        # Execute query
        if args.zone:
            results = checker.check_machine_type_availability(
                zone=args.zone,
                machine_type_name=args.machine_type,
                family=args.family
            )
        elif args.all_regions:
            results = checker.check_machine_type_across_regions(
                machine_type_name=args.machine_type,
                family=args.family
            )
        else:  # region specified
            results = checker.check_machine_type_in_region(
                region=args.region,
                machine_type_name=args.machine_type,
                family=args.family
            )

        # Format and display
        format_output(results, args.format, args.show_zones)

    except Exception as e:
        print(f"Error: {e}", file=sys.stderr)
        import traceback
        traceback.print_exc()
        sys.exit(1)


if __name__ == "__main__":
    main()
