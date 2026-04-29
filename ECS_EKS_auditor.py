import boto3
from datetime import datetime, timedelta

def audit_containers(session, regions):
    results = {"ECS": [], "EKS": []}
    
    end_time = datetime.now()
    start_time = end_time - timedelta(days=7)
    
    for region in regions:
        print(f"[*] Auditing Containers in {region}...")
        ecs = session.client('ecs', region_name=region)
        eks = session.client('eks', region_name=region)
        cw = session.client('cloudwatch', region_name=region)

        # --- 1. ECS CLUSTER AUDIT (With Fargate Protection & Pagination) ---
        ecs_paginator = ecs.get_paginator('list_clusters')
        for page in ecs_paginator.paginate():
            for cluster_arn in page['clusterArns']:
                cluster_name = cluster_arn.split('/')[-1]
                
                # Check cluster metrics (Valid for EC2-backed clusters)
                metrics = cw.get_metric_statistics(
                    Namespace='AWS/ECS',
                    MetricName='CPUUtilization',
                    Dimensions=[{'Name': 'ClusterName', 'Value': cluster_name}],
                    StartTime=start_time,
                    EndTime=end_time,
                    Period=86400, # 1 day periods are safer for CW limits
                    Statistics=['Average']
                )
                
                # Take the overall average for the week
                datapoints = metrics.get('Datapoints', [])
                avg_cpu = sum(d['Average'] for d in datapoints) / len(datapoints) if datapoints else 0
                
                # Safety Check: Does this cluster actually have running services/tasks?
                service_paginator = ecs.get_paginator('list_services')
                total_services = 0
                for svc_page in service_paginator.paginate(cluster=cluster_name):
                    total_services += len(svc_page['serviceArns'])

                # If CPU is under 5% AND it has services, it's overprovisioned EC2.
                # If CPU is 0% and it has 0 services, it's a completely abandoned cluster.
                if avg_cpu < 5:
                    if total_services == 0:
                        results['ECS'].append({
                            "Cluster": cluster_name,
                            "Region": region,
                            "Avg_CPU": "0% (No EC2 Metrics)",
                            "Services_Count": 0,
                            "Issue": "Completely Empty Cluster",
                            "Suggestion": "Delete cluster to clean up environment."
                        })
                    elif datapoints: # It has metrics, so it's EC2 backed and wasteful
                        results['ECS'].append({
                            "Cluster": cluster_name,
                            "Region": region,
                            "Avg_CPU": f"{round(avg_cpu, 2)}%",
                            "Services_Count": total_services,
                            "Issue": "Severely Underutilized EC2 Cluster",
                            "Suggestion": "Consolidate services or switch to Fargate."
                        })

        # --- 2. EKS CLUSTER AUDIT (With Fargate Profile Protection) ---
        eks_paginator = eks.get_paginator('list_clusters')
        for page in eks_paginator.paginate():
            for cluster_name in page['clusters']:
                
                # Check for Managed Node Groups
                nodegroups = eks.list_nodegroups(clusterName=cluster_name)['nodegroups']
                
                # Check for Fargate Profiles
                fargate_profiles = eks.list_fargate_profiles(clusterName=cluster_name)['fargateProfileNames']
                
                # Note: Self-managed