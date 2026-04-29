import boto3
from datetime import datetime, timedelta

def get_billing_analysis(session=None):
    # Use the provided session (billing profile) or default
    if session:
        ce = session.client('ce', region_name='us-east-1')
    else:
        ce = boto3.client('ce', region_name='us-east-1')

    # Look at the last 30 days for the most accurate current run-rate
    end_date = datetime.now().strftime('%Y-%m-%d')
    start_date = (datetime.now() - timedelta(days=30)).strftime('%Y-%m-%d')

    try:
        response = ce.get_cost_and_usage(
            TimePeriod={'Start': start_date, 'End': end_date},
            Granularity='MONTHLY',
            Metrics=['UnblendedCost'],
            GroupBy=[
                {'Type': 'DIMENSION', 'Key': 'SERVICE'},
                {'Type': 'DIMENSION', 'Key': 'USAGE_TYPE'} # <--- KEY ADDITION
            ]
        )

        service_costs = []
        for period in response['ResultsByTime']:
            for group in period['Groups']:
                service_name = group['Keys'][0]
                usage_type = group['Keys'][1]
                cost_amount = float(group['Metrics']['UnblendedCost']['Amount'])

                # Only include items that actually cost money (> $0.01)
                if cost_amount > 0.01:
                    service_costs.append({
                        'service': service_name,
                        'usage_type': usage_type,
                        'cost': cost_amount
                    })
        
        # Sort by highest cost first for the AI and UI
        service_costs.sort(key=lambda x: x['cost'], reverse=True)
        return service_costs

    except Exception as e:
        print(f"    [!] Billing Error: {e}")
        return []

if __name__ == "__main__":
    # Test locally
    print(get_billing_analysis())