import csv

def generate_kill_map(data):
    filename = "aws_resource_dependency_map.csv"
    with open(filename, mode='w', newline='') as file:
        writer = csv.writer(file)
        # Header for the Engineering Lead
        writer.writerow(["Region", "Resource Type", "Resource ID", "Status", "Parent/Related ID", "Waste Reason", "Risk Level"])

        for region, findings in data.get('global_findings', {}).items():
            # 1. Map Snapshots to Volumes
            for snap in findings.get('compute_ec2', {}).get('snapshots', []):
                if snap.get('Orphaned'):
                    writer.writerow([region, "Snapshot", snap['ID'], "Orphaned", "N/A", "No active AMI or Volume", "Low"])

            # 2. Map Volumes to Instances
            for vol in findings.get('storage_ec2_other', {}).get('unattached_volumes', []):
                writer.writerow([region, "EBS Volume", vol['id'], "Available", "None", "Unattached for >7 days", "Medium"])

            # 3. Map IPs to NAT/Instances
            for ip in findings.get('storage_ec2_other', {}).get('orphaned_ips', []):
                writer.writerow([region, "Elastic IP", ip, "Unassociated", "None", "Charging while idle", "Low"])

    return filename