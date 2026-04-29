import json
import boto3
from datetime import datetime, timedelta

# --- ALL PLUGINS IMPORTED ---
from costanalyser import get_billing_analysis        
from ec2_other import analyze_ec2_other_waste
from ec2_lifecycle import get_ec2_lifecycle_data
from s3_vpc_auditor import audit_s3_and_vpc
from RDS_ELB_auditor import audit_rds_and_elb
from ECS_EKS_auditor import audit_containers
from final_trio_auditor import audit_final_trio

def get_dynamic_regions(billing_session):
    """Discovery phase: Find where the money is going."""
    print("[*] Identifying active regions from billing data...")
    ce = billing_session.client('ce', region_name='us-east-1')
    
    end = datetime.now().strftime('%Y-%m-%d')
    start = (datetime.now() - timedelta(days=30)).strftime('%Y-%m-%d')
    
    try:
        response = ce.get_cost_and_usage(
            TimePeriod={'Start': start, 'End': end},
            Granularity='MONTHLY',
            Metrics=['UnblendedCost'],
            GroupBy=[{'Type': 'DIMENSION', 'Key': 'REGION'}]
        )
        
        active_regions = []
        for group in response['ResultsByTime'][0]['Groups']:
            region_name = group['Keys'][0]
            cost = float(group['Metrics']['UnblendedCost']['Amount'])
            if cost > 0.50 and region_name != "No Region":
                active_regions.append(region_name)
                print(f"    - Found Active Region: {region_name} (${cost:.2f})")
        return active_regions
    except Exception as e:
        print(f"    [!] Billing Discovery Error (likely permissions): {e}")
        return ['eu-west-1', 'us-east-1'] # Safe defaults if CE is blocked

def master_scan(engineer_profile, billing_profile):
    print(f"\n{'='*60}")
    print(f"🚀 DYNAMIC MULTI-ROLE GLOBAL AUDIT")
    print(f"{'='*60}")
    
    # 1. Start with Billing Discovery
    billing_session = boto3.Session(profile_name=billing_profile)
    target_regions = get_dynamic_regions(billing_session)
    
    master_inventory = {
        "scan_metadata": {
            "timestamp": datetime.now().isoformat(),
            "profile_engineer": engineer_profile,
            "profile_billing": billing_profile,
            "active_regions": target_regions
        },
        "billing_summary": get_billing_analysis(billing_session),
        "global_findings": {}
    }

    # 2. Deep-dive into Active Regions
    for region in target_regions:
        print(f"\n🌍 Auditing {region} with profile '{engineer_profile}'...")
        try:
            # Create the Engineer Session for this specific region
            reg_session = boto3.Session(profile_name=engineer_profile, region_name=region)

            # Test basic connectivity
            sts = reg_session.client('sts')
            identity = sts.get_caller_identity()
            print(f"    [+] Connected as: {identity['Arn']}")

            master_inventory["global_findings"][region] = {
                "compute_ec2": get_ec2_lifecycle_data(reg_session, region),
                "storage_ec2_other": analyze_ec2_other_waste(reg_session, region),
                "infrastructure": audit_s3_and_vpc(reg_session, [region]),
                "db_and_network": audit_rds_and_elb(reg_session, [region]),
                "compute_clusters": audit_containers(reg_session, [region])
            }

            # Print summary of findings
            findings = master_inventory["global_findings"][region]
            print(f"    [+] Findings: EC2={len(findings['compute_ec2']['instances'])} instances, {len(findings['compute_ec2']['snapshots'])} snapshots")
            print(f"    [+] Findings: ELB={len(findings['db_and_network']['ELB'])} load balancers")

        except Exception as e:
            print(f"    [!] Region {region} Audit Failed: {e}")
            import traceback
            traceback.print_exc()
            # Still create empty structure so JSON is valid
            master_inventory["global_findings"][region] = {
                "compute_ec2": {"instances": [], "snapshots": [], "asgs": []},
                "storage_ec2_other": {"unattached_volumes": [], "orphaned_ips": []},
                "infrastructure": {"S3": [], "VPC_NAT": [], "EIP": []},
                "db_and_network": {"RDS": [], "ELB": []},
                "compute_clusters": None
            }

    # 3. Save to Disk
    output_file = "global_master_inventory.json"
    with open(output_file, "w") as f:
        json.dump(master_inventory, f, indent=4, default=str)
    
    print(f"\n[✔] COMPLETE. Multi-role audit saved. File size: {len(json.dumps(master_inventory))} bytes")

if __name__ == "__main__":
    # Ensure you are logged into BOTH profiles via AWS SSO
    master_scan(engineer_profile='engineer', billing_profile='billing')
