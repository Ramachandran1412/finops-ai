import boto3
from datetime import datetime, timedelta

def audit_rds_and_elb(session, regions):
    results = {"RDS": [], "ELB": []}
    
    # 14 days ago from right now
    end_time = datetime.now()
    start_time = end_time - timedelta(days=14)
    
    for region in regions:
        print(f"[*] Auditing RDS & ELB in {region}...")
        rds = session.client('rds', region_name=region)
        elb = session.client('elbv2', region_name=region)
        cw = session.client('cloudwatch', region_name=region)

        # --- 1. RDS IDLE AUDIT (With Pagination) ---
        rds_paginator = rds.get_paginator('describe_db_instances')
        for page in rds_paginator.paginate():
            for db in page['DBInstances']:
                db_id = db['DBInstanceIdentifier']
                
                metrics = cw.get_metric_statistics(
                    Namespace='AWS/RDS',
                    MetricName='DatabaseConnections',
                    Dimensions=[{'Name': 'DBInstanceIdentifier', 'Value': db_id}],
                    StartTime=start_time,
                    EndTime=end_time,
                    Period=86400, # 1 day per datapoint (safer for CW limits)
                    Statistics=['Maximum']
                )
                
                datapoints = metrics.get('Datapoints', [])
                # FIX: Take the max of the maximums, not the sum
                max_conn = max([d['Maximum'] for d in datapoints]) if datapoints else 0
                
                if max_conn == 0:
                    results['RDS'].append({
                        "ID": db_id,
                        "Region": region,
                        "Class": db['DBInstanceClass'],
                        "Issue": "Zero Active Connections (14 days)",
                        "Suggestion": "Snapshot and Delete, or convert to Aurora Serverless v2."
                    })

        # --- 2. LOAD BALANCER IDLE AUDIT (With Pagination) ---
        elb_paginator = elb.get_paginator('describe_load_balancers')
        for page in elb_paginator.paginate():
            for lb in page['LoadBalancers']:
                lb_arn = lb['LoadBalancerArn']
                lb_name = lb['LoadBalancerName']
                lb_type = lb['Type']
                
                # CloudWatch requires specific dimension formats for ELBv2
                # e.g., app/my-load-balancer/50dc6c495c0c9188
                if lb_type == 'application':
                    metric_name = 'RequestCount'
                    namespace = 'AWS/ApplicationELB'
                    dimension_value = lb_arn.split(':loadbalancer/')[1] 
                elif lb_type == 'network':
                    metric_name = 'ActiveFlowCount'
                    namespace = 'AWS/NetworkELB'
                    dimension_value = lb_arn.split(':loadbalancer/')[1]
                else:
                    continue # Skip gateway load balancers for this specific check

                metrics = cw.get_metric_statistics(
                    Namespace=namespace,
                    MetricName=metric_name,
                    Dimensions=[{'Name': 'LoadBalancer', 'Value': dimension_value}],
                    StartTime=start_time,
                    EndTime=end_time,
                    Period=86400, # 1 day per datapoint
                    Statistics=['Sum']
                )
                
                datapoints = metrics.get('Datapoints', [])
                # For sums, adding them up across the 14 days is correct
                total_activity = sum(d['Sum'] for d in datapoints) if datapoints else 0
                
                if total_activity == 0:
                    results['ELB'].append({
                        "ID": lb_name,
                        "Name": lb_name,
                        "Arn": lb_arn,
                        "Type": lb_type,
                        "Region": region,
                        "Issue": "Zero Traffic Detected (14 days)",
                        "Savings": "$20+/mo (Base hourly charge)"
                    })

    return results