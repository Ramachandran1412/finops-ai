import json
import requests
import pandas as pd
from collections import defaultdict


def call_ollama(prompt, model_name="llama3", temperature=0.1, timeout=120):
    """Helper function to execute local AI calls with dynamic models."""
    url = "http://localhost:11434/api/generate"
    try:
        response = requests.post(url, json={
            "model": model_name,
            "prompt": prompt,
            "stream": False,
            "options": {
                "temperature": temperature,
                "num_ctx": 4096
            }
        }, timeout=timeout)
        return response.json().get('response', "AI generation failed.")
    except Exception as e:
        return f"Connection Error to Ollama ({model_name}): {e}"


def correlate_billing_with_resources(billing_df, findings):
    """
    Correlates billing data (service + usage_type) with actual resource findings.
    Returns a structured dictionary mapping services to their cost and related resources.
    """
    service_resource_map = defaultdict(lambda: {
        "total_cost": 0,
        "usage_types": defaultdict(lambda: {"cost": 0, "count": 0}),
        "findings": defaultdict(list),
        "waste_categories": defaultdict(int)
    })
    
    # Aggregate billing data by service
    for _, row in billing_df.iterrows():
        service = row.get('service', 'Unknown')
        usage_type = row.get('usage_type', 'Other')
        cost = float(row.get('cost', 0))
        
        service_resource_map[service]["total_cost"] += cost
        service_resource_map[service]["usage_types"][usage_type]["cost"] += cost
        service_resource_map[service]["usage_types"][usage_type]["count"] += 1
    
    # Map findings to services
    for region, region_data in findings.items():
        for category, resources in region_data.items():
            if isinstance(resources, dict):
                for res_type, items_list in resources.items():
                    if isinstance(items_list, list):
                        for item in items_list:
                            if item.get('Issue') or item.get('Orphaned'):
                                # Determine the service from category
                                if 'ec2' in category.lower() or 'compute' in category.lower():
                                    service_key = "Amazon EC2"
                                elif 's3' in category.lower():
                                    service_key = "Amazon Simple Storage Service"
                                elif 'rds' in category.lower():
                                    service_key = "Amazon Relational Database Service"
                                elif 'elb' in category.lower():
                                    service_key = "Elastic Load Balancing"
                                elif 'eks' in category.lower() or 'ecs' in category.lower():
                                    service_key = "Amazon Elastic Container Service"
                                else:
                                    service_key = category
                                
                                res_id = item.get('ID') or item.get('id') or item.get('PublicIP') or item.get('Name') or "Unknown"
                                issue = item.get('Issue') or "Orphaned"
                                
                                service_resource_map[service_key]["findings"][res_type].append({
                                    "id": res_id,
                                    "issue": issue,
                                    "region": region,
                                    "details": item
                                })
                                service_resource_map[service_key]["waste_categories"][res_type] += 1
    
    return dict(service_resource_map)

def generate_resource_specific_insights(service_map):
    """
    Generates detailed insights per resource type with usage type breakdown.
    """
    insights = {}
    
    for service, data in service_map.items():
        insights[service] = {
            "total_cost": data["total_cost"],
            "usage_types": dict(data["usage_types"]),
            "waste_breakdown": {
                "resource_types": dict(data["waste_categories"]),
                "total_issues": sum(data["waste_categories"].values())
            },
            "findings_summary": {}
        }
        
        # Build findings summary
        for res_type, findings_list in data["findings"].items():
            insights[service]["findings_summary"][res_type] = {
                "count": len(findings_list),
                "examples": findings_list[:3]  # Show top 3 examples
            }
    
    return insights

def generate_service_prompts(service_map, billing_df):
    """
    Generates targeted AI prompts for each top service with usage type analysis.
    """
    service_prompts = {}
    
    # Get top 5 services by cost
    sorted_services = sorted(service_map.items(), key=lambda x: x[1]["total_cost"], reverse=True)[:5]
    
    for service, data in sorted_services:
        total_service_cost = data["total_cost"]
        total_issues = sum(data["waste_categories"].values())
        
        # Get usage type breakdown
        usage_breakdown = "\n".join([
            f"  - {usage_type}: ${details['cost']:.2f} ({details['count']} line items)"
            for usage_type, details in sorted(data["usage_types"].items(), 
                                              key=lambda x: x[1]["cost"], reverse=True)[:5]
        ])
        
        # Get waste categories breakdown
        waste_breakdown = "\n".join([
            f"  - {res_type}: {count} resources flagged"
            for res_type, count in sorted(data["waste_categories"].items(), 
                                          key=lambda x: x[1], reverse=True)
        ])
        
        # Get detailed findings
        findings_detail = ""
        for res_type, findings_list in data["findings"].items():
            if findings_list:
                findings_detail += f"\n{res_type}:\n"
                for item in findings_list[:3]:
                    findings_detail += f"  - [{item['region']}] {item['id']}: {item['issue']}\n"
        
        service_prompts[service] = {
            "total_cost": total_service_cost,
            "total_issues": total_issues,
            "usage_breakdown": usage_breakdown,
            "waste_breakdown": waste_breakdown,
            "findings_detail": findings_detail
        }
    
    return service_prompts

def compile_finops_prompt(data=None, json_filepath="global_master_inventory.json"):
    if data is None:
        try:
            with open(json_filepath, "r") as f:
                data = json.load(f)
        except Exception as e:
            return f"Error loading JSON: {e}"
    elif isinstance(data, str):
        try:
            # Accept either a JSON string or a file path
            data = json.loads(data)
        except Exception:
            try:
                with open(data, "r") as f:
                    data = json.load(f)
            except Exception as e:
                return f"Error loading JSON: {e}"

    billing_df = pd.DataFrame(data.get("billing_summary", []))
    findings = data.get("global_findings", {})

    # --- 1. OPTIMIZE BILLING DATA FOR ANALYSIS ---
    total_spend = billing_df['cost'].sum()
    
    # Identify the Top 3 Services by cost
    service_totals = billing_df.groupby('service')['cost'].sum().sort_values(ascending=False)
    top_3_services = service_totals.head(3).index.tolist()
    top_3_costs = service_totals.head(3).to_dict()
    
    # Extract top usage types across all services (not just line items)
    top_usage_types = billing_df.groupby('usage_type')['cost'].sum().sort_values(ascending=False).head(10)

    # --- 2. CORRELATE BILLING WITH RESOURCES ---
    service_resource_map = correlate_billing_with_resources(billing_df, findings)
    service_insights = generate_resource_specific_insights(service_resource_map)
    service_prompts = generate_service_prompts(service_resource_map, billing_df)

    # --- 3. BUILD COMPREHENSIVE FINDINGS SUMMARY ---
    total_resources_scanned = 0
    total_issues_found = 0
    issues_by_type = defaultdict(int)
    regional_issues = defaultdict(int)
    
    for region, region_data in findings.items():
        for category, resources in region_data.items():
            if isinstance(resources, dict):
                for res_type, items_list in resources.items():
                    if isinstance(items_list, list):
                        total_resources_scanned += len(items_list)
                        for item in items_list:
                            if item.get('Issue') or item.get('Orphaned'):
                                total_issues_found += 1
                                issues_by_type[res_type] += 1
                                regional_issues[region] += 1

    # --- 4. GENERATE THE COMPREHENSIVE DYNAMIC PROMPT ---
    prompt = f"""
SYSTEM ROLE: You are a Principal FinOps Auditor. You are cynical, precise, and highly mathematical.

═══════════════════════════════════════════════════════════════
ACCOUNT CONTEXT & COST OVERVIEW
═══════════════════════════════════════════════════════════════
Total Monthly Spend: ${total_spend:.2f}
Resources Scanned: {total_resources_scanned:,}
Issues Identified: {total_issues_found}

TOP 3 SPENDING SERVICES (Focus 85% analysis here):
"""
    
    for idx, service in enumerate(top_3_services, 1):
        cost = top_3_costs.get(service, 0)
        pct = (cost / total_spend * 100) if total_spend > 0 else 0
        prompt += f"\n  {idx}. {service}: ${cost:.2f} ({pct:.1f}% of total)"
    
    prompt += f"""

═══════════════════════════════════════════════════════════════
TOP COST DRIVERS BY USAGE TYPE (Cross-Service Analysis)
═══════════════════════════════════════════════════════════════
"""
    for usage_type, cost in top_usage_types.head(8).items():
        pct = (cost / total_spend * 100) if total_spend > 0 else 0
        prompt += f"  • {usage_type}: ${cost:.2f} ({pct:.1f}%)\n"

    prompt += f"""

═══════════════════════════════════════════════════════════════
WASTE IDENTIFICATION SUMMARY
═══════════════════════════════════════════════════════════════
Total Issues Found: {total_issues_found}

Issues by Resource Type:
"""
    for res_type, count in sorted(issues_by_type.items(), key=lambda x: x[1], reverse=True):
        prompt += f"  • {res_type}: {count} issues\n"
    
    prompt += "\nIssues by Region:\n"
    for region, count in sorted(regional_issues.items(), key=lambda x: x[1], reverse=True)[:5]:
        prompt += f"  • {region}: {count} issues\n"

    # --- 5. ADD DETAILED SERVICE-SPECIFIC ANALYSIS ---
    prompt += f"""

═══════════════════════════════════════════════════════════════
DETAILED SERVICE-LEVEL ANALYSIS
═══════════════════════════════════════════════════════════════
"""

    for service, service_data in list(service_prompts.items())[:5]:
        prompt += f"""
SERVICE: {service}
─────────────────────────────────────────────────────────────
Monthly Cost: ${service_data['total_cost']:.2f}
Waste Issues: {service_data['total_issues']} resources flagged

Usage Type Breakdown (Cost Distribution):
{service_data['usage_breakdown']}

Waste Categories:
{service_data['waste_breakdown']}

Flagged Resources (Sample):
{service_data['findings_detail'] if service_data['findings_detail'] else '  - No detailed findings available'}
"""

    prompt += f"""

═══════════════════════════════════════════════════════════════
REQUIRED OUTPUT
═══════════════════════════════════════════════════════════════
Based on the data above, provide:

1. **Top 5 Cost Reduction Opportunities** (with estimated savings)
2. **Quick Wins** (High impact, low effort changes)
3. **Risk Assessment** (What could break if we optimize too aggressively)
4. **Resource-Specific Recommendations** (Per service with actionable steps)
5. **Estimated Monthly Savings** (If all recommendations are implemented)

Be specific with resource IDs and provide step-by-step remediation instructions.
"""

    return prompt


def run_cost_optimization_analysis(data=None, model_name="llama3", temperature=0.2, timeout=240):
    prompt = compile_finops_prompt(data=data)
    if isinstance(prompt, str) and prompt.startswith("Error"):
        return prompt
    return call_ollama(prompt=prompt, model_name=model_name, temperature=temperature, timeout=timeout)


def generate_resource_type_prompt(resource_type, billing_df, findings, region=None):
    """
    Generates a detailed prompt for a specific resource type (e.g., 'EC2', 'RDS', 'S3').
    Can optionally filter by region.
    
    Args:
        resource_type: The resource type (e.g., 'EC2', 'RDS', 'S3')
        billing_df: Billing DataFrame
        findings: Findings dictionary from global_master_inventory.json
        region: Optional region filter
    
    Returns:
        A detailed prompt focused on that resource type and its usage patterns
    """
    
    resource_type_lower = resource_type.lower()
    
    # Filter billing data by resource type
    billing_filtered = billing_df[
        billing_df['service'].str.contains(resource_type, case=False, na=False) |
        billing_df['usage_type'].str.contains(resource_type, case=False, na=False)
    ].copy()
    
    if billing_filtered.empty:
        return f"No billing data found for resource type: {resource_type}"
    
    # Calculate metrics
    total_cost = billing_filtered['cost'].sum()
    usage_types = billing_filtered.groupby('usage_type')['cost'].sum().sort_values(ascending=False)
    top_usage = usage_types.head(10)
    
    # Get findings for this resource type
    resource_findings = []
    for region_name, region_data in findings.items():
        if region and region != region_name:
            continue
        
        for category, resources in region_data.items():
            if resource_type_lower in category.lower():
                if isinstance(resources, dict):
                    for res_type, items_list in resources.items():
                        if isinstance(items_list, list):
                            for item in items_list:
                                if item.get('Issue') or item.get('Orphaned'):
                                    res_id = item.get('ID') or item.get('id') or item.get('PublicIP') or item.get('Name') or "Unknown"
                                    resource_findings.append({
                                        'region': region_name,
                                        'type': res_type,
                                        'id': res_id,
                                        'issue': item.get('Issue') or 'Orphaned',
                                        'details': item
                                    })
    
    # Build the prompt
    prompt = f"""
RESOURCE-SPECIFIC COST ANALYSIS: {resource_type.upper()}
═══════════════════════════════════════════════════════════════

Total {resource_type} Monthly Cost: ${total_cost:.2f}
Resources with Issues: {len(resource_findings)}

USAGE TYPE BREAKDOWN (Highest Cost First):
"""
    
    for usage_type, cost in top_usage.items():
        pct = (cost / total_cost * 100) if total_cost > 0 else 0
        line_items = len(billing_filtered[billing_filtered['usage_type'] == usage_type])
        prompt += f"  • {usage_type}: ${cost:.2f} ({pct:.1f}%) - {line_items} line items\n"
    
    prompt += f"""
FLAGGED RESOURCES ({len(resource_findings)} issues):
─────────────────────────────────────────────────────────────
"""
    
    # Group findings by type
    findings_by_type = defaultdict(list)
    for finding in resource_findings:
        findings_by_type[finding['type']].append(finding)
    
    for res_type, items in findings_by_type.items():
        prompt += f"\n{res_type} ({len(items)} issues):\n"
        for item in items[:5]:  # Show first 5
            prompt += f"  - [{item['region']}] {item['id']}: {item['issue']}\n"
        if len(items) > 5:
            prompt += f"  ... and {len(items) - 5} more\n"
    
    prompt += f"""

ANALYSIS REQUIRED:
─────────────────────────────────────────────────────────────
1. Which usage types represent actual waste vs. necessary costs?
2. What is the monthly savings potential for each usage type?
3. Are there architectural improvements (e.g., instance downsizing, 
   reserved instances, consolidation)?
4. For each flagged resource, what is the remediation priority?
5. Estimated implementation timeline and effort.

"""
    
    return prompt


def generate_usage_type_analysis_prompt(billing_df, findings, usage_type_filter=None):
    """
    Generates a focused prompt analyzing costs by usage type patterns.
    Useful for understanding cost distribution across infrastructure patterns.
    
    Args:
        billing_df: Billing DataFrame
        findings: Findings dictionary
        usage_type_filter: Optional substring to filter specific usage types
    
    Returns:
        A detailed prompt analyzing usage type patterns and waste
    """
    
    if usage_type_filter:
        billing_filtered = billing_df[
            billing_df['usage_type'].str.contains(usage_type_filter, case=False, na=False)
        ].copy()
    else:
        billing_filtered = billing_df.copy()
    
    # Get top usage types
    usage_totals = billing_filtered.groupby('usage_type').agg({
        'cost': 'sum',
        'service': 'first'
    }).sort_values('cost', ascending=False)
    
    # Analyze usage type patterns
    prompt = f"""
USAGE TYPE PATTERN ANALYSIS
═══════════════════════════════════════════════════════════════

Total Spend Analyzed: ${billing_filtered['cost'].sum():.2f}

TOP USAGE TYPES BY COST:
"""
    
    for idx, (usage_type, row) in enumerate(usage_totals.head(15).iterrows(), 1):
        service = row['service']
        cost = row['cost']
        pct = (cost / billing_filtered['cost'].sum() * 100)
        prompt += f"{idx:2d}. {usage_type}\n    Service: {service}\n    Cost: ${cost:.2f} ({pct:.1f}%)\n\n"
    
    prompt += """
QUESTIONS FOR AI ANALYSIS:
─────────────────────────────────────────────────────────────
1. Which usage types are high-cost but potentially avoidable?
2. Are there seasonal patterns or growth trends visible?
3. What consolidation opportunities exist?
4. Which usage types have the highest waste potential?
5. Recommend reserved capacity or commitment-based pricing for 
   the top 5 most stable usage types.

"""
    
    return prompt

if __name__ == "__main__":
    """
    Example usage of the optimized prompt generation functions.
    """
    
    # Load the inventory data
    import sys
    
    try:
        with open("global_master_inventory.json", "r") as f:
            data = json.load(f)
    except FileNotFoundError:
        print("Error: global_master_inventory.json not found. Run audits first.")
        sys.exit(1)
    
    billing_df = pd.DataFrame(data.get("billing_summary", []))
    findings = data.get("global_findings", {})
    
    # Option 1: Generate comprehensive account-wide prompt
    print("=" * 70)
    print("GENERATING COMPREHENSIVE ACCOUNT-WIDE ANALYSIS PROMPT")
    print("=" * 70)
    comprehensive_prompt = compile_finops_prompt("global_master_inventory.json")
    print(comprehensive_prompt)
    
    # Option 2: Generate EC2-specific prompt
    print("\n\n" + "=" * 70)
    print("GENERATING EC2-SPECIFIC ANALYSIS PROMPT")
    print("=" * 70)
    ec2_prompt = generate_resource_type_prompt("EC2", billing_df, findings)
    print(ec2_prompt)
    
    # Option 3: Generate RDS-specific prompt
    print("\n\n" + "=" * 70)
    print("GENERATING RDS-SPECIFIC ANALYSIS PROMPT")
    print("=" * 70)
    rds_prompt = generate_resource_type_prompt("RDS", billing_df, findings)
    print(rds_prompt)
    
    # Option 4: Generate usage type analysis
    print("\n\n" + "=" * 70)
    print("GENERATING USAGE TYPE PATTERN ANALYSIS")
    print("=" * 70)
    usage_prompt = generate_usage_type_analysis_prompt(billing_df, findings)
    print(usage_prompt)
