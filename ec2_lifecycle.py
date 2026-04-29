import boto3
from datetime import datetime

def get_ec2_lifecycle_data(session, region='us-east-1'):
    # FIX 1: Bind the clients to the specific region being audited
    ec2 = session.client('ec2', region_name=region)
    asg = session.client('autoscaling', region_name=region)
    print(f"[*] Auditing EC2 Lifecycle in {region}...")

    # --- 1. INSTANCES (With Pagination) ---
    instance_report = []
    ec2_paginator = ec2.get_paginator('describe_instances')
    for page in ec2_paginator.paginate():
        for reservation in page['Reservations']:
            for ins in reservation['Instances']:
                # Only pull the Name tag to save JSON space
                tags = {tag['Key']: tag['Value'] for tag in ins.get('Tags', [])}
                instance_report.append({
                    'ID': ins['InstanceId'],
                    'State': ins['State']['Name'],
                    'Type': ins['InstanceType'],
                    'LaunchTime': ins['LaunchTime'].strftime('%Y-%m-%d'),
                    'Name': tags.get('Name', 'Untagged')
                })

    # --- 2. GATHER ACTIVE RESOURCES FOR CROSS-REFERENCING ---
    # We need all active Volumes and AMIs to know if a snapshot is truly orphaned
    active_volumes = set()
    vol_paginator = ec2.get_paginator('describe_volumes')
    for page in vol_paginator.paginate():
        for vol in page['Volumes']:
            active_volumes.add(vol['VolumeId'])

    active_amis = set()
    ami_paginator = ec2.get_paginator('describe_images')
    for page in ami_paginator.paginate(Owners=['self']):
        for img in page['Images']:
            active_amis.add(img['ImageId'])

    # --- 3. AMIs & SNAPSHOTS (The Safe Orphan Logic) ---
    snap_report = []
    snap_paginator = ec2.get_paginator('describe_snapshots')
    
    for page in snap_paginator.paginate(OwnerIds=['self']):
        for s in page['Snapshots']:
            is_orphaned = False
            desc = s.get('Description', '')
            vol_id = s.get('VolumeId')

            # ORPHAN RULE 1: If it's an AMI snapshot, is the AMI still registered?
            if 'ami-' in desc:
                if not any(ami in desc for ami in active_amis):
                    is_orphaned = True
            
            # ORPHAN RULE 2: If it's a Volume snapshot, does the Volume still exist?
            # (Note: vol-ffffffff indicates a copied snapshot that lost its origin ID)
            elif vol_id and vol_id != 'vol-ffffffff':
                if vol_id not in active_volumes:
                    is_orphaned = True
            
            # ORPHAN RULE 3: No recognizable ties to active infrastructure
            else:
                is_orphaned = True

            # Only append if it's actually orphaned to keep the JSON lean for the AI
            if is_orphaned:
                snap_report.append({
                    'ID': s['SnapshotId'],
                    'Size': s['VolumeSize'],
                    'StartTime': s['StartTime'].strftime('%Y-%m-%d'),
                    'Orphaned': True
                })

    # --- 4. AUTO SCALING GROUPS (With Pagination) ---
    asg_report = []
    asg_paginator = asg.get_paginator('describe_auto_scaling_groups')
    for page in asg_paginator.paginate():
        for g in page['AutoScalingGroups']:
            asg_report.append({
                'Name': g['AutoScalingGroupName'],
                'Desired': g['DesiredCapacity'],
                'Min': g['MinSize'],
                'Max': g['MaxSize']
            })

    return {
        "instances": instance_report,
        "snapshots": snap_report, # Now contains ONLY true orphans
        "asgs": asg_report
    }