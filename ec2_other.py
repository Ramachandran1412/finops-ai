import boto3

def analyze_ec2_other_waste(session, region='us-east-1'):
    # Ensure the client is bound to the specific region being audited
    ec2 = session.client('ec2', region_name=region)
    print(f"[*] Auditing ec2-other waste in {region}...")
    
    # --- 1. UNATTACHED VOLUMES (With Pagination) ---
    unattached_list = []
    vol_paginator = ec2.get_paginator('describe_volumes')
    
    # Filter directly at the API level for 'available' (unattached) volumes
    for page in vol_paginator.paginate(Filters=[{'Name': 'status', 'Values': ['available']}]):
        for v in page['Volumes']:
            unattached_list.append({
                'ID': v['VolumeId'],          # Capitalized to match your JSON format
                'SizeGB': v['Size'],
                'Type': v['VolumeType'],
                'Zone': v['AvailabilityZone'],
                'Issue': 'Unattached EBS Volume',
                'Orphaned': True
            })

    # --- 2. ORPHANED ELASTIC IPs (The Safe Method) ---
    # describe_addresses does not require pagination in boto3
    eips = ec2.describe_addresses().get('Addresses', [])
    orphaned_ips = []
    
    for ip in eips:
        # A truly orphaned IP has no AssociationId. 
        # If it has an AssociationId, it is actively routing traffic somewhere.
        if 'AssociationId' not in ip:
            orphaned_ips.append({
                'PublicIP': ip['PublicIp'],
                'AllocationId': ip['AllocationId'],
                'Issue': 'Unassociated Elastic IP',
                'Orphaned': True
            })

    return {
        "unattached_volumes": unattached_list,
        "orphaned_ips": orphaned_ips
    }