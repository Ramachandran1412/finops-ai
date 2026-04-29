import json
import requests
import pandas as pd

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

def extract_summaries(data):
    """Safely extracts data into a high-level summary and a granular detailed list."""
    billing_df = pd.DataFrame(data.get("billing_summary", []))
    findings = data.get("global_findings", {})

    if billing_df.empty:
        return None, None

    # 1. High-Level Summary for the "Director" AI
    service_totals = billing_df.groupby('service')['cost'].sum().sort_values(ascending=False).to_dict()
    
    inventory_counts = {}
    high_risk_details = []
    
    for region, region_data in findings.items():
        for category, resources in region_data.items():
            if isinstance(resources, dict):
                for res_type, items_list in resources.items():
                    if isinstance(items_list, list):
                        # Count the items for the summary
                        inventory_counts[res_type] = inventory_counts.get(res_type, 0) + len(items_list)
                        
                        # Save the heavy details for the Auditor
                        for item in items_list:
                            # Handle Dictionaries (Snapshots, S3, RDS, etc.)
                            if isinstance(item, dict) and (item.get('Issue') or item.get('Orphaned')):
                                res_id = item.get('ID') or item.get('id') or item.get('Name') or item.get('PublicIP') or item.get('Bucket') or item.get('Cluster') or "Unknown"
                                issue = item.get('Issue') or "Orphaned/Idle"
                                high_risk_details.append(f"[{region}] {res_type} ({res_id}): {issue}")
                            
                            # Handle raw Strings (Orphaned IPs)
                            elif isinstance(item, str):
                                high_risk_details.append(f"[{region}] {res_type}: {item} (Orphaned IP)")

    # Push cheap bulk items (snapshots/volumes) to the end so high-value items are seen first
    high_risk_details.sort(key=lambda x: "snapshot" in x.lower() or "volume" in x.lower())
    
    director_summary = {
        "Total Spend": billing_df['cost'].sum(),
        "Top Services": list(service_totals.items())[:5],
        "Resource Counts": inventory_counts
    }
    
    auditor_data = {
        "Billing Lines": billing_df[billing_df['cost'] > 0.5].to_dict('records'),
        "High Risk Resources": high_risk_details[:100] # Slice to top 100 to prevent context overflow
    }
    
    return director_summary, auditor_data

def run_global_analysis(data=None):
    """Main execution flow for the Two-Pass FinOps Audit."""
    
    # 1. Safe JSON Loading (Fallback if run from terminal)
    if data is None:
        try:
            with open("global_master_inventory.json", "r") as f:
                data = json.load(f)
        except Exception as e:
            return f"Error loading JSON from disk: {e}"

    # 2. The Bulletproof Unpacker (Handles double-encoded JSON strings)
    unpack_attempts = 0
    while isinstance(data, str) and unpack_attempts < 5:
        try:
            data = json.loads(data)
            unpack_attempts += 1
        except Exception:
            break

    if not isinstance(data, dict):
        return f"Critical Error: Expected a Dictionary, got {type(data)}."

    # 3. Extract Data safely
    director_summary, auditor_data = extract_summaries(data)
    if not director_summary:
        return "Cannot run AI analysis without billing data."

    # ==========================================
    # PASS 1: THE INTERMEDIATOR (Creates the Prompt)
    # ==========================================
    meta_prompt = f"""
    You are an AI Prompt Architect for a Cloud FinOps platform. 
    Look at this high-level summary of an AWS account's spend and inventory:
    
    {json.dumps(director_summary, indent=2)}
    
    YOUR TASK: Write a strict, customized 4-point set of instructions for a Forensic Cloud Auditor. 
    DO NOT perform the audit yourself. Tell the auditor EXACTLY what discrepancies, specific services, or high costs they need to focus on based on the data above. Make the instructions ruthless and financially focused.
    """
    
    # Using llama3 (or swap to phi3 if you have it downloaded for faster execution)
    dynamic_instructions = call_ollama(
        prompt=meta_prompt, 
        model_name="llama3", 
        temperature=0.3, 
        timeout=180  # Increased to 3 minutes for safety
    )
    
    if "Error" in dynamic_instructions:
        return f"Failed during Strategy Generation: {dynamic_instructions}"

    # ==========================================
    # PASS 2: THE AUDITOR (Executes the Prompt)
    # ==========================================
    final_audit_prompt = f"""
    SYSTEM ROLE: You are a Principal FinOps Auditor. Execute the following custom strategy perfectly.
    
    --- THE STRATEGY (Generated by the Director) ---
    {dynamic_instructions}
    
    --- THE GRANULAR DATA TO ANALYZE ---
    BILLING DATA:
    {json.dumps(auditor_data['Billing Lines'], indent=1)}
    
    HIGH-RISK INVENTORY IDs (Prioritized):
    {chr(10).join(auditor_data['High Risk Resources'])}
    
    OUTPUT FORMAT:
    Provide your forensic analysis followed by a Markdown table titled "Immediate Kill List" with columns: [Resource ID/Service] | [Waste Reason] | [Estimated Monthly Savings]. DO NOT hallucinate IDs.
    """
    
    # Strict execution parameters
    final_report = call_ollama(
        prompt=final_audit_prompt, 
        model_name="llama3", 
        temperature=0.0, 
        timeout=180
    )
    
    return final_report

if __name__ == "__main__":
    # Test execution locally
    print("Initiating FinOps AI Analysis...")
    print(run_global_analysis())