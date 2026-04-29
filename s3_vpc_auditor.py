import boto3
from datetime import datetime, timedelta

def audit_s3_and_vpc(session, regions=None):
    results = {"S3": [], "VPC_NAT": [], "EIP": []}
    
    # Get current region from the session
    current_region = session.region_name
    
    # --- 1. S3 GLOBAL AUDIT ---
    # S3 list_buckets is global, so we only run this once (e.g., if we're in us-east-1)
    if current_region == 'us-east-1':
        s3 = session.client('s3')
        print("[*] Auditing Global S3 Buckets...")
        try:
            buckets = s3.list_buckets()['Buckets']
            for b in buckets:
                name = b['Name']
                try:
                    s3.get_bucket_lifecycle_configuration(Bucket=name)
                    has_lifecycle = True
                except:
                    has_lifecycle = False
                    
                if not has_lifecycle:
                    results['S3'].append({
                        "Bucket": name,
                        "Issue": "No Lifecycle Policy",
                        "Suggestion": "Enable Intelligent-Tiering."
                    })
        except Exception as e:
            print(f"    [!] S3 Audit Failed: {e}")

    # --- 2. REGIONAL VPC AUDIT (NAT Gateways & Elastic IPs) ---
    print(f"[*] Auditing VPC Resources in {current_region}...")
    ec2 = session.client('ec2')
    cw = session.client('cloudwatch')
    
    # Audit NAT Gateways
    try:
        nats = ec2.describe_nat_gateways(Filters=[{'Name': 'state', 'Values': ['available']}])
        for nat in nats['NatGateways']:
            # Check for traffic in last 7 days
            metrics = cw.get_metric_statistics(
                Namespace='AWS/NATGateway',
                MetricName='BytesProcessedOut',
                Dimensions=[{'Name': 'NatGatewayId', 'Value': nat['NatGatewayId']}],
                StartTime=datetime.now() - timedelta(days=7),
                EndTime=datetime.now(),
                Period=604800,
                Statistics=['Sum']
            )
            
            bytes_processed = sum(d['Sum'] for d in metrics['Datapoints']) if metrics['Datapoints'] else 0
            if bytes_processed < 1024 * 1024: # Less than 1MB
                results['VPC_NAT'].append({
                    "ID": nat['NatGatewayId'],
                    "Region": current_region,
                    "BytesProcessed_7d": bytes_processed,
                    "Issue": "Idle NAT Gateway"
                })

        # Audit Orphaned Elastic IPs
        eips = ec2.describe_addresses()
        for ip in eips['Addresses']:
            if 'InstanceId' not in ip and 'NetworkInterfaceId' not in ip:
                results['EIP'].append({
                    "PublicIP": ip['PublicIp'],
                    "Region": current_region,
                    "Issue": "Unassociated Elastic IP"
                })
    except Exception as e:
        print(f"    [!] VPC/NAT Audit Failed in {current_region}: {e}")

    return results
