# jsontoprompt.py - Quick Reference Guide

## 📊 What Changed?

Your `jsontoprompt.py` script has been completely rewritten to create **intelligent, resource-aware prompts** that correlate billing data with actual infrastructure waste.

---

## 🎯 4 New Functions

### 1. **`compile_finops_prompt()`** - Main Comprehensive Prompt
Generates account-wide analysis with all metrics integrated.

```python
prompt = compile_finops_prompt("global_master_inventory.json")
# Send to AI → Get recommendations
```

**Output includes:**
✅ Total spend breakdown  
✅ Top 3 services with costs  
✅ Top 10 usage types (EC2 instance sizes, storage types, etc.)  
✅ Issues by resource type and region  
✅ Detailed service-level analysis  

---

### 2. **`generate_resource_type_prompt()`** - Deep-Dive per Service
Analyzes specific resource types (EC2, RDS, S3, etc.) with usage patterns.

```python
# Analyze just EC2
ec2_prompt = generate_resource_type_prompt("EC2", billing_df, findings)

# Focus on specific region
rds_prompt = generate_resource_type_prompt("RDS", billing_df, findings, region="us-east-1")
```

**Output includes:**
✅ Total cost for that service  
✅ All usage types (e.g., m5.large, t3.medium, EBS volumes)  
✅ Flagged resources with issues  
✅ Specific questions for AI  

---

### 3. **`generate_usage_type_analysis_prompt()`** - Pattern Analysis
Understand cost patterns through infrastructure usage types.

```python
# Analyze all usage patterns
usage_prompt = generate_usage_type_analysis_prompt(billing_df, findings)

# Focus on storage patterns
storage_prompt = generate_usage_type_analysis_prompt(billing_df, findings, usage_type_filter="EBS")
```

**Output includes:**
✅ Top 15 usage types by cost  
✅ Service breakdown  
✅ Infrastructure pattern questions  

---

### 4. **`correlate_billing_with_resources()`** - Internal Mapping
Links billing costs to actual resources identified by auditors.

```python
# This runs automatically in compile_finops_prompt()
# But you can use it directly:
service_map = correlate_billing_with_resources(billing_df, findings)
```

**Output:**
```
Maps services to:
- Total cost
- All usage types
- Flagged resources with issues
- Waste categories
```

---

## 🚀 How to Use

### Quick Start
```python
from jsontoprompt import compile_finops_prompt
import json

# Load data (from run_global_audit.py)
prompt = compile_finops_prompt("global_master_inventory.json")

# Send to your AI
import requests
response = requests.post(
    "http://localhost:11434/api/generate",
    json={"model": "llama3", "prompt": prompt}
)
print(response.json()['response'])
```

### Multiple Service Analysis
```python
from jsontoprompt import generate_resource_type_prompt
import pandas as pd
import json

with open("global_master_inventory.json") as f:
    data = json.load(f)

billing_df = pd.DataFrame(data["billing_summary"])
findings = data["global_findings"]

# Analyze each service
for service in ["EC2", "RDS", "S3", "ELB"]:
    prompt = generate_resource_type_prompt(service, billing_df, findings)
    print(f"\n=== {service} ===\n{prompt}")
```

---

## 📈 Key Improvements Over Original

| Feature | Before | After |
|---------|--------|-------|
| **Cost Correlation** | Isolated billing items | Links costs to actual resources |
| **Usage Type Analysis** | None | Deep breakdown (instance types, storage, etc.) |
| **Resource Context** | Generic findings | Maps waste to cost drivers |
| **Waste Identification** | Simple orphan list | Categorized by resource type & region |
| **Prompt Structure** | Flat | Hierarchical with clear sections |
| **Flexibility** | One prompt only | 4 different prompt types |
| **Service Focus** | Account-wide | Per-service deep dives |
| **Region Support** | No filtering | Can focus on specific regions |

---

## 💡 Real-World Examples

### Example 1: "Where's the money going?"
```python
prompt = compile_finops_prompt("global_master_inventory.json")
# Shows: EC2 $2,850, RDS $1,200, S3 $650
# Broken down by usage type: m5.large $1,200, db.t3.medium $850, etc.
```

### Example 2: "Why is EC2 expensive?"
```python
ec2_prompt = generate_resource_type_prompt("EC2", billing_df, findings)
# Shows: 8 unattached volumes, 5 orphaned snapshots, 3 stopped instances
# Top usage: m5.large $1,200 (12 instances), t3.medium $600 (8 instances)
```

### Example 3: "What resources should we delete first?"
```python
# The prompts now show:
# - Volume id-123: Unattached 30 days, costs $50/month → DELETE
# - Snapshot snap-456: Orphaned AMI, costs $30/month → DELETE
# - EIP 10.0.0.1: Unused, costs $3/month → RELEASE
```

---

## 📊 Data Flow

```
global_master_inventory.json
     ↓
[Load billing_summary + global_findings]
     ↓
correlate_billing_with_resources()
     ↓ [Links costs to resources]
[service_resource_map created]
     ↓
Choose prompt type:
├─ compile_finops_prompt()              → Account-wide view
├─ generate_resource_type_prompt()      → EC2/RDS/S3 deep-dive
├─ generate_usage_type_analysis_prompt()→ Pattern analysis
└─ generate_service_prompts()           → Internal helper
     ↓
[AI-ready prompt]
     ↓
Send to Ollama/LLM → Get recommendations
```

---

## ✅ What You Can Now Do

- ✅ Understand which resources are costing money
- ✅ See usage patterns per service (instance sizes, storage types)
- ✅ Link costs to specific waste (orphaned volumes, stopped instances)
- ✅ Generate region-specific analysis
- ✅ Deep-dive into individual services
- ✅ Identify cost optimization patterns
- ✅ Get AI recommendations tied to actual resources
- ✅ Prioritize deletion/fixes by cost impact

---

## 🔍 Integration Points

### Used by:
- **app.py** - Dashboard refresh
- **local_finops_ai.py** - AI recommendations
- **Your custom scripts** - Can call directly

### Uses:
- **run_global_audit.py** - Generates `global_master_inventory.json`
- **costanalyser.py** - Provides billing data
- **All auditor scripts** - Provide findings (EC2, RDS, S3, etc.)

---

## 🎓 Function Parameters

### `compile_finops_prompt(json_filepath="global_master_inventory.json")`
- `json_filepath`: Path to inventory file
- Returns: Complete prompt string

### `generate_resource_type_prompt(resource_type, billing_df, findings, region=None)`
- `resource_type`: "EC2", "RDS", "S3", "ELB", etc.
- `billing_df`: DataFrame with columns [service, usage_type, cost]
- `findings`: Dict from global_findings
- `region`: Optional - filter to specific region
- Returns: Service-specific prompt string

### `generate_usage_type_analysis_prompt(billing_df, findings, usage_type_filter=None)`
- `billing_df`: Billing DataFrame
- `findings`: Findings dictionary
- `usage_type_filter`: Optional - substring to filter (e.g., "EBS", "RDS")
- Returns: Usage pattern analysis prompt

---

## 📝 Sample Prompt Output Sections

### Account Overview Section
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
```

### Usage Type Section
```
═══════════════════════════════════════════════════════════════
TOP COST DRIVERS BY USAGE TYPE (Cross-Service Analysis)
═══════════════════════════════════════════════════════════════
  • EC2 - m5.large Linux: $1,200.00 (22.1%)
  • RDS - db.t3.medium MySQL: $850.00 (15.6%)
  • EC2 - EBS Storage: $600.00 (11.0%)
```

### Waste Summary Section
```
═══════════════════════════════════════════════════════════════
WASTE IDENTIFICATION SUMMARY
═══════════════════════════════════════════════════════════════
Total Issues Found: 28

Issues by Resource Type:
  • orphaned_volumes: 8 issues
  • orphaned_snapshots: 5 issues
  • unattached_ips: 3 issues
  • stopped_instances: 2 issues
```

---

## 🛠️ Troubleshooting

| Problem | Solution |
|---------|----------|
| **"No billing data found"** | Check service name matches between auditors and billing data |
| **Empty results** | Ensure run_global_audit.py completed successfully |
| **Missing usage types** | Update costanalyser.py to use `USAGE_TYPE` in GroupBy |
| **Prompts too long** | Adjust the `[:N]` limits in functions to show fewer examples |

---

## 📚 See Also

- **JSONTOPROMPT_OPTIMIZATION_GUIDE.md** - Full technical documentation
- **run_global_audit.py** - Generates the inventory file
- **costanalyser.py** - Provides billing data
- **local_finops_ai.py** - Sends prompts to AI

---

## ⚡ Performance Tips

1. **Run in background for large inventories**
   ```python
   import multiprocessing
   p = multiprocessing.Process(target=compile_finops_prompt)
   p.start()
   ```

2. **Cache results if running multiple times**
   ```python
   prompt = compile_finops_prompt("global_master_inventory.json")
   with open("cached_prompt.txt", "w") as f:
       f.write(prompt)
   ```

3. **Filter before analysis**
   ```python
   # Only look at expensive services
   top_3_services = billing_df.groupby('service')['cost'].sum().nlargest(3)
   ```

---

**Last Updated**: April 28, 2026  
**Version**: 2.0 (Optimized)
