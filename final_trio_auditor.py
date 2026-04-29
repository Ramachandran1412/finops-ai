import boto3
from datetime import datetime, timedelta

def audit_final_trio(session, regions):
    results = {"DynamoDB": [], "CloudFront": [], "CloudSearch": []}
    
    # --- 1. DynamoDB (Global per Region) ---
    for region in regions:
        ddb = session.client('dynamodb', region_name=region)
        cw = session.client('cloudwatch', region_name=region)
        
        tables = ddb.list_tables()['TableNames']
        for table in tables:
            desc = ddb.describe_table(TableName=table)['Table']
            mode = desc.get('BillingModeSummary', {}).get('BillingMode', 'PROVISIONED')
            
            if mode == 'PROVISIONED':
                # Check if consumed capacity is < 10% of provisioned
                metrics = cw.get_metric_statistics(
                    Namespace='AWS/DynamoDB',
                    MetricName='ConsumedReadCapacityUnits',
                    Dimensions=[{'Name': 'TableName', 'Value': table}],
                    StartTime=datetime.now() - timedelta(days=14),
                    EndTime=datetime.now(),
                    Period=1209600,
                    Statistics=['Average']
                )
                avg_consumed = metrics['Datapoints'][0]['Average'] if metrics['Datapoints'] else 0
                provisioned = desc['ProvisionedThroughput']['ReadCapacityUnits']
                
                if provisioned > 5 and avg_consumed < (provisioned * 0.1):
                    results['DynamoDB'].append({
                        "Table": table, "Region": region,
                        "Issue": "Over-provisioned Capacity",
                        "Suggestion": "Switch to On-Demand (PAYG) mode."
                    })

    # --- 2. CloudFront (Global Service) ---
    cf = session.client('cloudfront')
    distros = cf.list_distributions()
    if 'Items' in distros.get('DistributionList', {}):
        for d in distros['DistributionList']['Items']:
            # If PriceClass is 'PriceClass_All' but traffic is low, suggest downgrade
            if d['PriceClass'] == 'PriceClass_All':
                results['CloudFront'].append({
                    "ID": d['Id'], "Domain": d['DomainName'],
                    "Issue": "Expensive Price Class (Global)",
                    "Suggestion": "Evaluate if PriceClass_100 (US/EU only) is sufficient."
                })

    # --- 3. CloudSearch (Global per Region) ---
    for region in regions:
        cs = session.client('cloudsearch', region_name=region)
        domains = cs.list_domain_names()['DomainNames']
        for domain, status in domains.items():
            results['CloudSearch'].append({
                "Domain": domain, "Region": region,
                "Issue": "Active Search Domain",
                "Suggestion": "Verify if still required; CloudSearch has high base hourly costs."
            })

    return results
