# Expression Language Specification

This document defines the expression language used in capability and primitive definitions for dynamic values, conditionals, and transformations.

## Overview

The expression language extends YAML with interpolation syntax that allows:
- Variable references (parameters, primitives, deployment metadata)
- Conditional expressions
- Built-in functions for transformation and validation

All expressions are enclosed in `${}` and can appear in any string value.

---

## Basic Syntax

### Variable Interpolation

```yaml
# Simple reference
name: "${parameters.vm_name}"

# Nested reference
host: "${primitives.databases.app-db.host}"

# Mixed with literal text
connection_string: "postgresql://admin@${primitives.databases.app-db.host}:5432/app"
```

### Expression Contexts

| Context | Syntax | Description |
|---------|--------|-------------|
| Parameters | `${parameters.<name>}` | User-provided parameter values |
| Primitives | `${primitives.<type>.<name>.<attr>}` | Primitive outputs |
| Deployment | `${deployment.<attr>}` | Deployment metadata |
| Environment | `${env.<name>}` | Environment variables |

---

## Conditionals

### Ternary Operator

```yaml
# condition ? value_if_true : value_if_false
size: "${parameters.enable_gpu ? 'xlarge' : parameters.vm_size}"

# Nested conditionals
tier: "${parameters.ha_enabled ? 'premium' : (parameters.environment == 'prod' ? 'standard' : 'basic')}"
```

### Comparison Operators

| Operator | Description | Example |
|----------|-------------|---------|
| `==` | Equal | `${parameters.env == 'prod'}` |
| `!=` | Not equal | `${parameters.size != 'small'}` |
| `>` | Greater than | `${parameters.replicas > 1}` |
| `>=` | Greater or equal | `${parameters.storage_gb >= 100}` |
| `<` | Less than | `${parameters.count < 10}` |
| `<=` | Less or equal | `${parameters.retention_days <= 30}` |

### Logical Operators

| Operator | Description | Example |
|----------|-------------|---------|
| `&&` | And | `${parameters.ha && parameters.env == 'prod'}` |
| `\|\|` | Or | `${parameters.gpu \|\| parameters.size == 'xlarge'}` |
| `!` | Not | `${!parameters.public_access}` |

### In Operator

```yaml
# Check membership in a list
allowed: "${parameters.region in ['eastus', 'westus', 'centralus']}"

# Negation
blocked: "${!(parameters.env in ['prod', 'staging'])}"
```

---

## Built-in Functions

### String Functions

| Function | Description | Example | Result |
|----------|-------------|---------|--------|
| `lower(s)` | Lowercase | `${lower('Hello')}` | `hello` |
| `upper(s)` | Uppercase | `${upper('Hello')}` | `HELLO` |
| `title(s)` | Title case | `${title('hello world')}` | `Hello World` |
| `trim(s)` | Remove whitespace | `${trim('  hi  ')}` | `hi` |
| `replace(s, old, new)` | Replace substring | `${replace('foo-bar', '-', '_')}` | `foo_bar` |
| `substr(s, start, len)` | Substring | `${substr('hello', 0, 2)}` | `he` |
| `length(s)` | String length | `${length('hello')}` | `5` |
| `split(s, delim)` | Split to list | `${split('a,b,c', ',')}` | `['a','b','c']` |
| `format(fmt, ...)` | Format string | `${format('%s-%02d', 'vm', 1)}` | `vm-01` |
| `regex_match(s, pattern)` | Regex test | `${regex_match('abc123', '^[a-z]+')}` | `true` |

### Numeric Functions

| Function | Description | Example | Result |
|----------|-------------|---------|--------|
| `min(a, b, ...)` | Minimum value | `${min(5, 3, 8)}` | `3` |
| `max(a, b, ...)` | Maximum value | `${max(5, 3, 8)}` | `8` |
| `ceil(n)` | Round up | `${ceil(4.2)}` | `5` |
| `floor(n)` | Round down | `${floor(4.8)}` | `4` |
| `abs(n)` | Absolute value | `${abs(-5)}` | `5` |
| `pow(base, exp)` | Power | `${pow(2, 10)}` | `1024` |

### Collection Functions

| Function | Description | Example | Result |
|----------|-------------|---------|--------|
| `length(list)` | List length | `${length(['a','b','c'])}` | `3` |
| `join(list, delim)` | Join to string | `${join(['a','b'], ',')}` | `a,b` |
| `contains(list, item)` | Check membership | `${contains(['a','b'], 'a')}` | `true` |
| `concat(list1, list2)` | Combine lists | `${concat([1,2], [3,4])}` | `[1,2,3,4]` |
| `first(list)` | First element | `${first(['a','b','c'])}` | `a` |
| `last(list)` | Last element | `${last(['a','b','c'])}` | `c` |
| `slice(list, start, end)` | Sublist | `${slice([1,2,3,4], 1, 3)}` | `[2,3]` |
| `sort(list)` | Sort ascending | `${sort([3,1,2])}` | `[1,2,3]` |
| `unique(list)` | Remove duplicates | `${unique([1,2,2,3])}` | `[1,2,3]` |
| `flatten(list)` | Flatten nested | `${flatten([[1,2],[3]])}` | `[1,2,3]` |

### Map/Object Functions

| Function | Description | Example | Result |
|----------|-------------|---------|--------|
| `keys(map)` | Get keys | `${keys({a:1, b:2})}` | `['a','b']` |
| `values(map)` | Get values | `${values({a:1, b:2})}` | `[1,2]` |
| `lookup(map, key, default)` | Safe lookup | `${lookup({a:1}, 'b', 0)}` | `0` |
| `merge(map1, map2)` | Merge maps | `${merge({a:1}, {b:2})}` | `{a:1,b:2}` |

### Network Functions

| Function | Description | Example | Result |
|----------|-------------|---------|--------|
| `cidr_subnet(cidr, bits, num)` | Calculate subnet | `${cidr_subnet('10.0.0.0/16', 8, 1)}` | `10.0.1.0/24` |
| `cidr_host(cidr, num)` | Calculate host IP | `${cidr_host('10.0.1.0/24', 5)}` | `10.0.1.5` |
| `cidr_netmask(cidr)` | Get netmask | `${cidr_netmask('10.0.0.0/16')}` | `255.255.0.0` |

### Type Conversion Functions

| Function | Description | Example | Result |
|----------|-------------|---------|--------|
| `tostring(v)` | Convert to string | `${tostring(42)}` | `"42"` |
| `tonumber(v)` | Convert to number | `${tonumber('42')}` | `42` |
| `tobool(v)` | Convert to boolean | `${tobool('true')}` | `true` |
| `tolist(v)` | Convert to list | `${tolist('a,b,c')}` | `['a','b','c']` |

### Encoding Functions

| Function | Description | Example |
|----------|-------------|---------|
| `base64encode(s)` | Encode to base64 | `${base64encode('hello')}` |
| `base64decode(s)` | Decode from base64 | `${base64decode('aGVsbG8=')}` |
| `jsonencode(v)` | Encode to JSON | `${jsonencode({a:1})}` |
| `jsondecode(s)` | Decode from JSON | `${jsondecode('{"a":1}')}` |
| `urlencode(s)` | URL encode | `${urlencode('a b')}` |

### UUID and Hash Functions

| Function | Description | Example |
|----------|-------------|---------|
| `uuid()` | Generate UUID | `${uuid()}` |
| `md5(s)` | MD5 hash | `${md5('hello')}` |
| `sha256(s)` | SHA256 hash | `${sha256('hello')}` |

---

## Complex Examples

### Dynamic Naming

```yaml
compute:
  name: "${lower(format('%s-%s-%s', deployment.name, parameters.environment, 'vm'))}"
  # Result: "myapp-prod-vm"
```

### Conditional Configuration

```yaml
database:
  name: app-db
  size: "${parameters.environment == 'prod' ? 'large' : 'small'}"
  high_availability: "${parameters.environment == 'prod'}"
  backup:
    retention_days: "${parameters.environment == 'prod' ? 30 : 7}"
    geo_redundant: "${parameters.environment == 'prod' && parameters.region in ['eastus', 'westus']}"
```

### Network Calculations

```yaml
network:
  name: app-network
  cidr: "${parameters.network_cidr}"

  subnets:
    - name: web-subnet
      cidr: "${cidr_subnet(parameters.network_cidr, 8, 0)}"  # .0.0/24
      type: public
    - name: app-subnet
      cidr: "${cidr_subnet(parameters.network_cidr, 8, 1)}"  # .1.0/24
      type: private
    - name: db-subnet
      cidr: "${cidr_subnet(parameters.network_cidr, 8, 2)}"  # .2.0/24
      type: database
```

### List Processing

```yaml
# Parameter: allowed_ips = "10.0.0.0/8,192.168.1.0/24,172.16.0.0/12"

firewall_rules:
  - name: allow-admin-access
    source: "${join(split(parameters.allowed_ips, ','), ',')}"
    # Or use directly since it's already comma-separated
```

### Conditional Resource Inclusion

For optional resources, use a boolean to control inclusion:

```yaml
parameters:
  - name: enable_cache
    type: boolean
    default: false

primitives:
  databases:
    - name: app-db
      engine: postgres
      # ... always included

    - name: cache
      engine: redis
      size: small
      _enabled: "${parameters.enable_cache}"  # Special field for conditional inclusion
```

### Environment-Specific Tags

```yaml
tags:
  environment: "${parameters.environment}"
  cost-center: "${parameters.environment == 'prod' ? 'PROD-001' : 'DEV-001'}"
  backup-policy: "${parameters.environment == 'prod' ? 'daily' : 'weekly'}"
  auto-shutdown: "${parameters.environment != 'prod'}"
```

### Computed Outputs

```yaml
outputs:
  - name: connection_info
    description: "Application connection details"
    value: |
      {
        "api_url": "https://${primitives.network.app-network.load_balancer.ip}/api",
        "db_host": "${primitives.databases.app-db.host}",
        "cache_host": "${parameters.enable_cache ? primitives.databases.cache.host : 'none'}"
      }
```

---

## Validation Expressions

Separate from value expressions, validation rules use the same syntax:

```yaml
capability:
  name: web-app

  parameters:
    - name: replicas
      type: integer
      default: 2
      validation:
        min: 1
        max: 100

    - name: environment
      type: enum
      enum_values: [dev, staging, prod]

    - name: vm_size
      type: enum
      enum_values: [small, medium, large, xlarge]

  # Cross-parameter validation
  validation:
    rules:
      - name: prod-requires-ha
        condition: "${parameters.environment == 'prod'}"
        require: "${parameters.replicas >= 2}"
        message: "Production environment requires at least 2 replicas"

      - name: gpu-size-requirement
        condition: "${parameters.enable_gpu}"
        require: "${parameters.vm_size in ['large', 'xlarge']}"
        message: "GPU workloads require large or xlarge VM size"

      - name: max-dev-resources
        condition: "${parameters.environment == 'dev'}"
        require: "${parameters.replicas <= 3 && parameters.vm_size in ['small', 'medium']}"
        message: "Dev environments limited to 3 replicas and medium size max"
```

---

## Expression Evaluation

### Evaluation Order

1. Parameter defaults applied
2. User parameter overrides applied
3. Expressions evaluated top-to-bottom
4. Primitive outputs resolved after creation
5. Validation rules checked

### Null Handling

```yaml
# Null-safe access with default
value: "${lookup(parameters, 'optional_param', 'default_value')}"

# Explicit null check
conditional: "${parameters.optional != null ? parameters.optional : 'fallback'}"
```

### Error Handling

Expressions that fail evaluation will:
1. Report the expression location and error
2. Fail the deployment (fail-fast)
3. Not perform partial deployments

```
Error: Expression evaluation failed
  Location: primitives.compute.app-server.size
  Expression: ${parameters.vm_size}
  Error: Parameter 'vm_size' is not defined
```

---

## Implementation Notes

### Parser Requirements

The expression parser must:
1. Tokenize `${}` expressions within strings
2. Build AST for expressions
3. Type-check function arguments
4. Evaluate with context (parameters, primitives, etc.)

### Security Considerations

- No arbitrary code execution
- No file system access
- No network access
- No environment variable access beyond explicitly passed
- Sandbox all function execution

### Performance

- Cache parsed expressions
- Lazy evaluation where possible
- Parallel evaluation of independent expressions

---

## Future Considerations

### Potential Additions

1. **List comprehensions**: `${[for x in list: upper(x)]}`
2. **Object comprehensions**: `${{for k, v in map: k => upper(v)}}`
3. **Template blocks**: Multi-line template strings
4. **Custom functions**: User-defined functions in capabilities

### Migration Path to CUE

If we outgrow this expression language, we can:
1. Build a YAML-to-CUE converter
2. Support both formats during transition
3. Deprecate YAML with expressions

---

## Quick Reference

```yaml
# Variables
${parameters.name}
${primitives.compute.vm.public_ip}
${deployment.region}
${env.SUBSCRIPTION_ID}

# Conditionals
${condition ? then : else}
${a == b}
${a && b}
${a || b}
${!a}
${x in [1, 2, 3]}

# Common Functions
${lower(s)}
${upper(s)}
${format('%s-%d', name, num)}
${join(list, ',')}
${split(s, ',')}
${length(x)}
${contains(list, item)}
${lookup(map, key, default)}
${cidr_subnet(cidr, bits, num)}
${min(a, b)}
${max(a, b)}
${base64encode(s)}
${uuid()}
```
