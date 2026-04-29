import boto3
import json
import requests
from datetime import datetime, timedelta

# --- CONFIGURATION ---
BILLING_PROFILE = "billing"
ENGINEER_PROFILE = "engineer"
OLLAMA_URL = "http://localhost:11434/api/generate"
MODEL = "llama3"

def get_session(profile_name):
    try:
        return boto3.Session(profile_name=profile_name)
    except Exception as e:
        print(f"Error: Could not find profile '{profile_name}'. Check ~/.aws/credentials")
        exit(1)

def harvest_billing_data(session):
    """Uses the billing-readonly profile to get cost breakdown."""
    ce = session.client('ce', region_name='us-east-1')
    end = datetime.now().strftime('%Y-%m-%d')
    start = (datetime.now() - timedelta(days=30)).strftime('%Y-%m-%d')
    
    response = ce.get_cost_and_usage(
        TimePeriod={'Start': start, 'End': end},
        Granularity='MONTHLY',
        Metrics=['UnblendedCost'],
        GroupBy=[{'Type': 'DIMENSION', 'Key': 'SERVICE'}]
    )
    return {g['Keys'][0]: float(g['Metrics']['UnblendedCost']['Amount']) for g in response['ResultsByTime'][0]['Groups']}

def harvest_resource_data(session):
    """Uses the engineer profile to get technical waste details."""
    ec2 = session.client('ec2')
    
    # 1. Get Stopped Instances
    instances = ec2.describe_instances(Filters=[{'Name': 'instance-state-name', 'Values': ['stopped']}])
    stopped_list = []
    for r in instances['Reservations']:
        for i in r['Instances']:
            stopped_list.append({
                "ID": i['InstanceId'],
                "Type": i['InstanceType'],
                "Launch": i['LaunchTime'].strftime('%Y-%m-%d'),
                "Name": next((t['Value'] for t in i.get('Tags', []) if t['Key'] == 'Name'), "Unnamed")
            })

    # 2. Get Orphaned Snapshots
    snapshots = ec2.describe_snapshots(OwnerIds=['self'])['Snapshots']
    orphaned_snaps = [s['SnapshotId'] for s in snapshots if "ami-" not in s.get('Description', '')]
    
    return {
        "stopped_instances": stopped_list,
        "orphaned_count": len(orphaned_snaps),
        "total_snapshots": len(snapshots)
    }

def consult_local_ai(billing, resources):
    """Feeds combined multi-role data to Llama 3."""
    prompt = f"""
    System: You are a Senior FinOps Architect.
    Data from Billing Role: {json.dumps(billing)}
    Data from Engineer Role: {json.dumps(resources)}

    Task:
    1. Analyze the $1,131 'EC2-Other' cost vs the {resources['orphaned_count']} orphaned snapshots.
    2. Rank the {len(resources['stopped_instances'])} stopped instances by 'Delete Priority' (Oldest first).
    3. Calculate exact monthly savings if we purge snapshots (assume 10GB/ea).
    4. Provide a 1-page Executive Summary.
    """
    
    try:
        res = requests.post(OLLAMA_URL, json={"model": MODEL, "prompt": prompt, "stream": False})
        return res.json()['response']
    except:
        return "AI Offline. Is Ollama running?"

def main():
    print(f"\n{'='*60}")
    print(f" FINOPS AI ENGINE: MULTI-PROFILE MODE")
    print(f"{'='*60}")

    # Step 1: Billing Context
    print(f"[*] Accessing '{BILLING_PROFILE}' profile for Cost Explorer...")
    billing_session = get_session(BILLING_PROFILE)
    costs = harvest_billing_data(billing_session)

    # Step 2: Resource Context
    print(f"[*] Accessing '{ENGINEER_PROFILE}' profile for Resource Audit...")
    engineer_session = get_session(ENGINEER_PROFILE)
    resources = harvest_resource_data(engineer_session)

    # Step 3: Local Intelligence
    print(f"[*] Analyzing with Local Llama 3...")
    report = consult_local_ai(costs, resources)

    print(f"\n--- FINAL STRATEGIC REPORT ---")
    print(report)
    print(f"\n{'='*60}")

if __name__ == "__main__":
    main()
