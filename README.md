# Multi-Cloud Abstraction Platform

## Vision: Cloud as a Service (CaaS)

A platform that abstracts infrastructure complexity, enabling users to deploy complete capabilities across Azure, GCP, and on-premises Kubernetes without requiring provider-specific knowledge or direct cloud account access.

---

## Quick Links

- **[Architecture Overview](ARCHITECTURE.md)** - Complete system architecture with diagrams
- **[Getting Started](GETTING_STARTED.md)** - Implementation roadmap and development guide

---

## Core Concepts

### Two Personas

| Persona | Role | Interaction Level |
|---------|------|-------------------|
| **Platform Admin** | Define capabilities from primitives | "A WebApp capability = compute + storage + database + network" |
| **Consumer/User** | Deploy capabilities | "Deploy a WebApp to Azure West US 2" |

### Architecture Layers

1. **Service Catalog** - Discovery interface for available capabilities
2. **Capability Definitions** - Admin-composed stacks from primitives
3. **Primitive Abstraction** - Cloud-agnostic resource schemas
4. **Provider Translation** - Maps primitives to provider-specific resources
5. **Terraform Generation** - Outputs auditable .tf files
6. **Execution Layer** - Runs Terraform with credential delegation

### Target Providers

- **Azure** - Primary cloud target
- **GCP** - Secondary cloud target
- **Kubernetes** - On-premises target

### Primitives

The foundational building blocks:

- **Compute** - VMs, containers, serverless functions
- **Storage** - Block, object, file storage
- **Database** - Relational, document, key-value stores
- **Network** - Virtual networks, subnets, firewalls, load balancers

## Design Documents

### Core Design
- [Primitive Schemas](design/schemas/primitives.md) - Generic resource definitions
- [Expression Language](design/schemas/expression-language.md) - Dynamic values, conditionals, and functions
- [Capability Model](design/models/capability-composition.md) - How capabilities are composed
- [Provider Selection](design/models/provider-selection.md) - Logic for choosing target providers

### Resource Planning
- [Resource Bundles](design/models/resource-bundles.md) - Common workload patterns and recommended configurations

### Implementation
- [Terraform Generation Engine](design/models/terraform-generation.md) - How capabilities are translated to Terraform

### Provider Adapters
- [Azure Adapter](design/adapters/azure-adapter.md) - Complete mapping of primitives to Azure resources
- [GCP Adapter](design/adapters/gcp-adapter.md) - Complete mapping of primitives to GCP resources
- [Kubernetes Adapter](design/adapters/kubernetes-adapter.md) - Complete mapping of primitives to Kubernetes resources

### Tools
- [Availability Checkers](tools/README.md) - Query Azure and GCP for resource availability

## Key Design Goals

1. **Abstraction** - Users think in capabilities, not cloud resources
2. **Auditability** - Generated Terraform enables review and compliance
3. **Portability** - Same capability definition works across providers
4. **Extensibility** - New providers and primitives can be added
5. **Security** - Centralized credential management via EntraID
