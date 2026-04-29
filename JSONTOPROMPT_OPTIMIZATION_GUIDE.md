# jsontoprompt.py - Optimization Guide

## Overview

The `jsontoprompt.py` script has been completely optimized to create **intelligent, resource-aware cost analysis prompts** that correlate billing data with actual resource findings.

### Key Improvements

#### 1. **Billing-to-Resource Correlation**
- **Before**: Just listed top 20 line items independently
- **After**: Links billing data (service + usage_type) to actual resources identified by auditors
- **Benefit**: AI gets context about *which resources* are costing money and *what issues* they have

#### 2. **Usage Type Analysis**
- **Before**: No usage type granularity
- **After**: Deep analysis of usage patterns across services
  - Groups costs by usage type (e.g., "EC2 - On-Demand Linux instances")
  - Shows distribution within each service
  - Identifies cost drivers at operational level
- **Benefit**: Highlights patterns like over-provisioned instances or storage waste

#### 3. **Resource-Specific Insights**
- **Before**: Generic account-wide summary
- **After**: Generates 4 specialized prompt types:
  1. **Comprehensive Account-Wide** - Full analysis with all metrics
  2. **Resource-Type Specific** (EC2, RDS, S3, etc.) - Deep dive into single service
  3. **Region-Filtered** - Focus on specific geographic areas
  4. **Usage Type Pattern Analysis** - Understand infrastructure patterns

#### 4. **Waste Category Mapping**
- **Before**: Just listed "Orphaned" resources
- **After**: 
  - Maps findings to cost categories (which cost driver does this waste belong to?)
  - Shows breakdown: "unattached_volumes: 15 issues, orphaned_ips: 8 issues"
  - Links cost to actual resources
- **Benefit**: AI can prioritize which resources to fix based on cost impact

#### 5. **Enhanced Prompt Structure**
New sections in generated prompts:
- **Account Context & Cost Overview** - High-level picture
- **Top Cost Drivers by Usage Type** - Cross-service patterns
- **Waste Identification Summary** - Issues by type and region
- **Detailed Service-Level Analysis** - Per-service deep dive
- **Required Output** - Specific, actionable guidance for AI

---

## Function Reference

### 1. `compile_finops_prompt(json_filepath)`
**Main function** - Generates comprehensive account-wide analysis prompt.

```python
prompt = compile_finops_prompt("global_master_inventory.json")
```

**Output includes:**
- Total spend with top 3 services breakdown
- Top 10 usage types across all services
- Issue count by resource type and region
- Detailed service-level analysis (top 5 services)
- Structured requirements for AI output

---

### 2. `correlate_billing_with_resources(billing_df, findings)`
**Helper function** - Maps billing data to actual resource findings.

```python
service_map = correlate_billing_with_resources(billing_df, findings)
```

**Returns:**
```
{
  "Amazon EC2": {
    "total_cost": 2500.50,
    "usage_types": {
      "EC2 - m5.large Linux": {"cost": 1200.00, "count": 3},
      "EC2 - EBS Volume": {"cost": 800.00, "count": 10}
    },
    "findings": {
      "unattached_volumes": [
        {"id": "vol-12345", "issue": "Unattached for 30 days", ...}
      ]
    },
    "waste_categories": {"unattached_volumes": 5, "orphaned_snapshots": 2}
  }
}
```

---

### 3. `generate_resource_type_prompt(resource_type, billing_df, findings, region=None)`
**Specialized prompt** - Deep-dive into specific resource type (EC2, RDS, S3, etc.).

```python
# EC2-specific analysis
ec2_prompt = generate_resource_type_prompt("EC2", billing_df, findings)

# RDS analysis for specific region
rds_prompt = generate_resource_type_prompt("RDS", billing_df, findings, region="us-east-1")
```

**What it includes:**
- Total cost for that resource type
- Breakdown of all usage types for that service
- Flagged resources with issues and details
- Specific analysis questions for the AI
- Instance type recommendations

**Example EC2 prompt output:**
```
RESOURCE-SPECIFIC COST ANALYSIS: EC2
═══════════════════════════════════════════════════════════════

Total EC2 Monthly Cost: $2,850.75
Resources with Issues: 23

USAGE TYPE BREAKDOWN (Highest Cost First):
  • EC2 - m5.large Linux: $1,200.00 (42.1%) - 12 line items
  • EC2 - t3.medium Windows: $850.50 (29.8%) - 8 line items
  • EC2 - Snapshots: $400.00 (14.0%) - 5 line items
  ...

FLAGGED RESOURCES (23 issues):
─────────────────────────────────────────────────────────────

unattached_volumes (8 issues):
  - [us-east-1] vol-12345: Unattached for 30 days
  - [us-west-2] vol-67890: Unattached for 45 days
  ...
```

---

### 4. `generate_usage_type_analysis_prompt(billing_df, findings, usage_type_filter=None)`
**Pattern analysis** - Understand infrastructure patterns through usage types.

```python
# Analyze all usage types
usage_prompt = generate_usage_type_analysis_prompt(billing_df, findings)

# Focus on specific pattern
storage_prompt = generate_usage_type_analysis_prompt(billing_df, findings, 
                                                    usage_type_filter="EBS")
```

**What it includes:**
- Top 15 usage types by cost
- Service associated with each usage type
- Questions for AI about cost optimization

---

## Usage Examples

### Example 1: Generate Complete Account Analysis
```python
from jsontoprompt import compile_finops_prompt

# Generate main prompt
prompt = compile_finops_prompt("global_master_inventory.json")

# Send to local Ollama
import requests
response = requests.post(
    "http://localhost:11434/api/generate",
    json={
        "model": "llama3",
        "prompt": prompt,
        "stream": False
    }
)

print(response.json()['response'])
```

### Example 2: Analyze EC2 Costs & Usage Patterns
```python
from jsontoprompt import generate_resource_type_prompt
import pandas as pd
import json

with open("global_master_inventory.json") as f:
    data = json.load(f)

billing_df = pd.DataFrame(data.get("billing_summary", []))
findings = data.get("global_findings", {})

# Get EC2-specific insights
ec2_prompt = generate_resource_type_prompt("EC2", billing_df, findings)

# Send to AI for analysis
ai_recommendations = send_to_ai(ec2_prompt)  # Your AI function
```

### Example 3: Compare Multiple Services
```python
services = ["EC2", "RDS", "S3", "ELB"]

for service in services:
    prompt = generate_resource_type_prompt(service, billing_df, findings)
    print(f"\n{'='*60}\n{service} ANALYSIS\n{'='*60}")
    print(prompt)
    # Save each prompt to file
    with open(f"analysis_{service}.txt", "w") as f:
        f.write(prompt)
```

### Example 4: Regional Cost Analysis
```python
# Analyze each region separately
regions = ["us-east-1", "us-west-2", "eu-west-1"]

for region in regions:
    ec2_prompt = generate_resource_type_prompt(
        "EC2", 
        billing_df, 
        findings, 
        region=region
    )
    print(f"\nEC2 Analysis for {region}:")
    print(ec2_prompt)
```

---

## Data Flow Diagram

```
global_master_inventory.json
  ├─ billing_summary (service, usage_type, cost)
  └─ global_findings (region → category → resource_type → [issues])
        │
        ├─ Correlate: Link billing to resources
        │   └─ Create service_resource_map
        │
        ├─ Generate Insights: Extract patterns
        │   └─ Identify waste categories
        │
        └─ Create Prompts: Format for AI
            ├─ Comprehensive (compile_finops_prompt)
            ├─ Resource-specific (generate_resource_type_prompt)
            └─ Usage pattern (generate_usage_type_analysis_prompt)
```

---

## Key Metrics in Generated Prompts

### Billing Metrics
- **Total Monthly Spend**: Sum of all costs
- **Top Services**: By percentage of spend
- **Top Usage Types**: Infrastructure patterns
- **Cost per Resource Type**: Waste identification

### Resource Metrics
- **Total Resources Scanned**: From auditors
- **Total Issues Found**: Problematic resources
- **Issues by Type**: Distribution of problems
- **Issues by Region**: Geographic waste patterns

### Waste Metrics
- **Orphaned Resources**: Unattached/unused
- **Unused Services**: Not integrated
- **Resource Misconfigurations**: Sub-optimal setup
- **Estimated Savings**: From recommendations

---

## Integration with Auditors

Each auditor (ec2_lifecycle.py, s3_vpc_auditor.py, etc.) returns data like:

```json
{
  "instances": [{"ID": "i-123", "State": "running", ...}],
  "snapshots": [{"ID": "snap-456", "Orphaned": true, ...}]
}
```

The script automatically maps these to billing data:
1. **ec2_lifecycle findings** → Maps to "Amazon EC2" service
2. **s3_vpc_auditor findings** → Maps to "Amazon Simple Storage Service"
3. **RDS_ELB_auditor findings** → Maps to "RDS" and "ELB" services
4. **Etc.**

---

## Tips for Best Results

### 1. Ensure Billing Data Has Usage Types
```python
# costanalyser.py should group by SERVICE and USAGE_TYPE:
GroupBy=[
    {'Type': 'DIMENSION', 'Key': 'SERVICE'},
    {'Type': 'DIMENSION', 'Key': 'USAGE_TYPE'}  # Critical!
]
```

### 2. Auditors Should Flag Issues Clearly
Each resource should have either:
- `"Issue": "description"` - Specific problem
- `"Orphaned": true` - Detected as unused

### 3. Use Resource IDs Consistently
Make sure resources have identifiable fields:
- EC2: `ID`, `Name`
- RDS: `ID`
- S3: `Bucket`
- EIP: `PublicIP`

### 4. Test Individual Functions First
```python
# Test service correlation first
service_map = correlate_billing_with_resources(billing_df, findings)
print(json.dumps(service_map, indent=2))  # Verify mapping

# Then generate prompts
prompt = compile_finops_prompt()
```

---

## Output Examples

### Before (Old Version)
```
ACCOUNT CONTEXT:
- Total Monthly Spend: $5,432.10
- The Top 3 Spending Services are: Amazon EC2, Amazon RDS, Amazon S3
Focus 90% of your analysis strictly on these three services.

DATA INPUT 1: TOP 20 BILLING LINE ITEMS
[just a raw JSON list of line items]
```

### After (New Version)
```
═══════════════════════════════════════════════════════════════
ACCOUNT CONTEXT & COST OVERVIEW
═══════════════════════════════════════════════════════════════
Total Monthly Spend: $5,432.10
Resources Scanned: 243
Issues Identified: 28

TOP 3 SPENDING SERVICES (Focus 85% analysis here):
  1. Amazon EC2: $2,850.75 (52.4% of total)
  2. Amazon RDS: $1,200.00 (22.1% of total)
  3. Amazon S3: $650.50 (11.9% of total)

═══════════════════════════════════════════════════════════════
TOP COST DRIVERS BY USAGE TYPE (Cross-Service Analysis)
═══════════════════════════════════════════════════════════════
  • EC2 - m5.large Linux: $1,200.00 (22.1%)
  • RDS - db.t3.medium MySQL: $850.00 (15.6%)
  • EC2 - EBS Storage: $600.00 (11.0%)
  ...
```

---

## Troubleshooting

### Issue: "No billing data found for resource type X"
**Cause**: Service name mismatch between auditors and billing
**Fix**: Check service names in billing_df, adjust mapping in `correlate_billing_with_resources()`

### Issue: Prompts are too long
**Solution**: Modify the function to limit results:
```python
# In generate_service_prompts, change:
findings_list[:3]  # Show only 3 examples
# to:
findings_list[:1]  # Show only 1 example
```

### Issue: Usage types are generic
**Cause**: AWS billing data not detailed enough
**Fix**: Ensure costanalyser.py groups by both SERVICE and USAGE_TYPE in Cost Explorer

---

## Future Enhancements

- [ ] Add cost trend analysis (30-day, 60-day trends)
- [ ] Generate cost forecasts (extrapolate savings)
- [ ] Add service recommendation engine
- [ ] Support for multi-account analysis
- [ ] Export prompts to file (JSON/Markdown)
- [ ] Integration with external cost optimization APIs
