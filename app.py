import streamlit as st
import json
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import subprocess
import os
import csv

# --- 1. CONFIG & STYLING ---
st.set_page_config(page_title="Global FinOps Tool", layout="wide")

# --- 2. CORE FUNCTIONS ---

def refresh_aws_data():
    """Triggers the external audit script."""
    try:
        result = subprocess.run(["python3", "run_global_audit.py"], capture_output=True, text=True, check=True)
        return True, result.stdout
    except subprocess.CalledProcessError as e:
        return False, e.stderr


def aws_sso_login(profile_name):
    """Executes AWS SSO login for the given profile."""
    try:
        result = subprocess.run(["aws", "sso", "login", "--profile", profile_name], capture_output=True, text=True, check=True)
        return True, result.stdout
    except subprocess.CalledProcessError as e:
        return False, e.stderr or str(e)


def configure_aws_sso(sso_session_name, sso_start_url, sso_region, sso_scopes):
    """Configures AWS SSO session by writing to AWS config file."""
    try:
        import os
        aws_dir = os.path.expanduser("~/.aws")
        config_path = os.path.join(aws_dir, "config")

        # Ensure .aws directory exists
        os.makedirs(aws_dir, exist_ok=True)

        # Read existing config
        config_content = ""
        if os.path.exists(config_path):
            with open(config_path, 'r') as f:
                config_content = f.read()

        # Check if session already exists
        session_marker = f"[sso-session {sso_session_name}]"
        if session_marker in config_content:
            return True, "SSO session already configured"

        # Add SSO session configuration
        sso_config = f"""
{session_marker}
sso_start_url = {sso_start_url}
sso_region = {sso_region}
sso_registration_scopes = {sso_scopes}

"""

        # Write back to config file
        with open(config_path, 'a') as f:
            f.write(sso_config)

        return True, "SSO session configured successfully"
    except Exception as e:
        return False, f"Failed to configure SSO session: {str(e)}"


def configure_sso_profile(session_name, profile_name, account_id, role_name):
    """Configures a specific profile to use the SSO session."""
    try:
        import os
        aws_dir = os.path.expanduser("~/.aws")
        config_path = os.path.join(aws_dir, "config")

        # Ensure .aws directory exists
        os.makedirs(aws_dir, exist_ok=True)

        # Read existing config
        config_content = ""
        if os.path.exists(config_path):
            with open(config_path, 'r') as f:
                config_content = f.read()

        # Check if profile already exists
        profile_marker = f"[profile {profile_name}]"
        if profile_marker in config_content:
            return True, f"Profile {profile_name} already configured"

        # Add profile configuration
        profile_config = f"""
{profile_marker}
sso_session = {session_name}
sso_account_id = {account_id}
sso_role_name = {role_name}
region = us-east-1
output = json

"""

        # Write back to config file
        with open(config_path, 'a') as f:
            f.write(profile_config)

        return True, f"Profile {profile_name} configured successfully"
    except Exception as e:
        return False, f"Failed to configure profile {profile_name}: {str(e)}"
        profile_config = f"""
{profile_marker}
sso_session = {session_name}
sso_account_id = {account_id}
sso_role_name = {role_name}
region = us-east-1
output = json

"""

        # Write back to config file
        with open(config_path, 'a') as f:
            f.write(profile_config)

        return True, f"Profile {profile_name} configured successfully"
    except Exception as e:
        return False, f"Failed to configure profile {profile_name}: {str(e)}"


def load_data():
    if os.path.exists("global_master_inventory.json"):
        with open("global_master_inventory.json", "r") as f:
            return json.load(f)
    return None

def generate_dynamic_kill_map(data):
    """Service-Agnostic Crawler: Maps anything flagged as 'Orphaned' or an 'Issue'."""
    filename = "engineering_kill_map.csv"
    rows = []
    seen = set()
    
    for region, categories in data.get('global_findings', {}).items():
        for category_name, resources in categories.items():
            # Handle nested dicts (e.g., compute_ec2: {instances: [], snapshots: []})
            if isinstance(resources, dict):
                for sub_key, items in resources.items():
                    for item in items:
                        if isinstance(item, dict) and (item.get('Orphaned') or item.get('Issue')):
                            res_id = (
                                item.get('ID') or item.get('id') or item.get('Name') or
                                item.get('LoadBalancerArn') or item.get('Arn') or item.get('DBInstanceIdentifier') or
                                item.get('Bucket') or item.get('PublicIP')
                            )
                            if not res_id:
                                # Skip entries that cannot be resolved to a real resource identifier
                                continue
                            status = "Orphaned" if item.get('Orphaned') else item.get('Issue')
                            row_key = (region, category_name, sub_key, res_id, status)
                            if row_key in seen:
                                continue
                            seen.add(row_key)
                            rows.append({
                                "Service": f"{category_name} ({sub_key})",
                                "Region": region,
                                "Resource_ID": res_id,
                                "Status": status,
                                "Action": "DELETE/RELEASE"
                            })
    
    df = pd.DataFrame(rows)
    if not df.empty:
        df.to_csv(filename, index=False)
    return filename, df

# --- 3. UI HEADER & REFRESH ---
st.title("🌍 Global FinOps TOOL")

col_header, col_btn = st.columns([4, 1])
with col_btn:
    if st.button("🔄 Refresh Global Audit", use_container_width=True):
        with st.spinner("Executing Multi-Role Audit..."):
            success, msg = refresh_aws_data()
            if success:
                st.toast("Data Refreshed!", icon="✅")
            else:
                st.error("Audit Failed! Check terminal permissions.")

with st.sidebar:
    st.header("AWS SSO Configuration")
    st.write("Configure and authenticate AWS SSO profiles.")

    # SSO Session Configuration
    st.subheader("SSO Session Setup")
    sso_session_name = st.text_input("SSO Session Name", placeholder="my-sso-session")
    sso_start_url = st.text_input("SSO Start URL", placeholder="https://your-sso-portal.awsapps.com/start")
    sso_region = st.text_input("SSO Region", value="us-east-1", placeholder="us-east-1")
    sso_scopes = st.text_input("SSO Registration Scopes", value="sso:account:access", placeholder="sso:account:access")

    if st.button("Configure SSO Session", use_container_width=True):
        if not sso_session_name or not sso_start_url:
            st.error("Please enter SSO Session Name and Start URL")
        else:
            with st.spinner("Configuring SSO session..."):
                success, msg = configure_aws_sso(sso_session_name, sso_start_url, sso_region, sso_scopes)
                if success:
                    st.success("SSO session configured successfully!")
                else:
                    st.error(f"SSO configuration failed: {msg}")

    st.markdown("---")

    # Profile Configuration Section
    st.subheader("Profile Setup")
    col1, col2 = st.columns(2)

    with col1:
        st.write("**Billing Profile**")
        billing_account = st.text_input("Account ID", key="billing_account", placeholder="123456789012")
        billing_role = st.text_input("Role Name", key="billing_role", placeholder="BillingRole")

        if st.button("Setup Billing Profile", use_container_width=True):
            if not billing_account or not billing_role:
                st.error("Please enter Account ID and Role Name for billing")
            else:
                with st.spinner("Setting up billing profile..."):
                    success, msg = configure_sso_profile(sso_session_name, "billing", billing_account, billing_role)
                    if success:
                        st.success("Billing profile configured!")
                    else:
                        st.error(f"Billing profile setup failed: {msg}")

        if st.button("Login Billing Profile", use_container_width=True):
            with st.spinner("Opening browser for billing login..."):
                success, msg = aws_sso_login("billing")
                if success:
                    st.success("Billing profile authenticated!")
                else:
                    st.error(f"Billing login failed: {msg}")

    with col2:
        st.write("**Engineer Profile**")
        engineer_account = st.text_input("Account ID", key="engineer_account", placeholder="123456789012")
        engineer_role = st.text_input("Role Name", key="engineer_role", placeholder="EngineerRole")

        if st.button("Setup Engineer Profile", use_container_width=True):
            if not engineer_account or not engineer_role:
                st.error("Please enter Account ID and Role Name for engineer")
            else:
                with st.spinner("Setting up engineer profile..."):
                    success, msg = configure_sso_profile(sso_session_name, "engineer", engineer_account, engineer_role)
                    if success:
                        st.success("Engineer profile configured!")
                    else:
                        st.error(f"Engineer profile setup failed: {msg}")

        if st.button("Login Engineer Profile", use_container_width=True):
            with st.spinner("Opening browser for engineer login..."):
                success, msg = aws_sso_login("engineer")
                if success:
                    st.success("Engineer profile authenticated!")
                else:
                    st.error(f"Engineer login failed: {msg}")

    st.markdown("---")
    st.write("**Instructions:**")
    st.write("1. Configure SSO session")
    st.write("2. Setup each profile with Account ID & Role")
    st.write("3. Login to each profile")
    st.write("4. Run the audit")


data = load_data()

if data:
    st.sidebar.info(f"Last Scan: {data['scan_metadata']['timestamp']}")
    
    # --- 4. BILLING VISUALIZATION ---
    st.header("💰 Top Spenders (Service-Agnostic)")
    df_bill = pd.DataFrame(data['billing_summary'])
    if not df_bill.empty:
        df_bill['cost'] = pd.to_numeric(df_bill['cost'], errors='coerce').fillna(0)
        total_cost = df_bill['cost'].sum()

        budget_target = st.number_input(
            "Monthly Budget Target ($)",
            min_value=0.0,
            value=100000.0,
            step=100.0,
            format="%.2f",
            help="Set your target budget to see utilization against actual spend."
        )

        utilization_pct = 0.0
        if budget_target > 0:
            utilization_pct = min(total_cost / budget_target * 100, 999.9)

        st.metric("Total Monthly Cost", f"${total_cost:,.2f}")

        gauge_max = max(budget_target * 1.2, total_cost * 1.1, 1)
        gauge_figure = go.Figure(go.Indicator(
            mode="gauge+number+delta",
            value=total_cost,
            number={'prefix': "$"},
            delta={
                'reference': budget_target,
                'relative': True,
                'valueformat': '.0%'
            },
            gauge={
                'axis': {'range': [0, gauge_max], 'tickprefix': '$'},
                'bar': {'color': 'darkblue'},
                'steps': [
                    {'range': [0, budget_target * 0.5], 'color': 'lightgreen'},
                    {'range': [budget_target * 0.5, budget_target], 'color': 'gold'},
                    {'range': [budget_target, gauge_max], 'color': 'lightcoral'}
                ],
                'threshold': {
                    'line': {'color': "red", 'width': 4},
                    'thickness': 0.75,
                    'value': budget_target
                }
            },
            title={'text': 'Budget Utilization'}
        ))
        st.plotly_chart(gauge_figure, use_container_width=True)

        # Overall cost utilization by service
        service_cost = (
            df_bill.groupby('service', dropna=False)['cost']
            .sum()
            .sort_values(ascending=False)
            .reset_index()
        )
        service_cost['pct_of_total'] = (service_cost['cost'] / total_cost * 100).round(1)

        # Service/usage comparison pivot
        top_services = service_cost.head(8)['service'].tolist()
        top_usage = (
            df_bill.groupby('usage_type', dropna=False)['cost']
            .sum()
            .sort_values(ascending=False)
            .head(8)
            .index.tolist()
        )
        pivot_cost = (
            df_bill[df_bill['service'].isin(top_services) & df_bill['usage_type'].isin(top_usage)]
            .pivot_table(index='service', columns='usage_type', values='cost', aggfunc='sum', fill_value=0)
        )

        fig_matrix = px.imshow(
            pivot_cost,
            labels={'x': 'Usage Type', 'y': 'Service', 'color': 'Cost ($)'},
            x=pivot_cost.columns,
            y=pivot_cost.index,
            title='Service vs Usage Type Cost Matrix',
            aspect='auto'
        )
        st.plotly_chart(fig_matrix, use_container_width=True)

        fig_service = px.bar(
            service_cost.head(10),
            x='service',
            y='cost',
            color='pct_of_total',
            title='Top Services by Cost',
            labels={'cost': 'Cost ($)', 'service': 'Service', 'pct_of_total': '% of Total'}
        )
        st.plotly_chart(fig_service, use_container_width=True)

        # Usage type details
        usage_cost = (
            df_bill.groupby('usage_type', dropna=False)['cost']
            .sum()
            .sort_values(ascending=False)
            .reset_index()
        )
        usage_cost['pct_of_total'] = (usage_cost['cost'] / total_cost * 100).round(1)

        fig_usage = px.treemap(
            usage_cost.head(12),
            path=['usage_type'],
            values='cost',
            title='Top Usage Types by Cost',
            labels={'cost': 'Cost ($)', 'usage_type': 'Usage Type'}
        )
        st.plotly_chart(fig_usage, use_container_width=True)

        with st.expander('View cost utilization details by usage type'):
            st.dataframe(
                usage_cost.rename(columns={
                    'usage_type': 'Usage Type',
                    'cost': 'Cost ($)',
                    'pct_of_total': '% of Total Spend'
                }).head(20),
                use_container_width=True
            )
    else:
        st.warning('No billing summary data available. Please refresh the audit.')

    # --- 5. AI OPTIMIZATION STRATEGY ---
    st.header("🤖 AI Optimization Strategy")
    optimization_mode = st.selectbox(
        "AI Optimization Mode",
        [
            "Overall Cost Optimization",
            "Service Deep Dive",
            "Usage Type Analysis"
        ]
    )
    model_choice = st.selectbox("AI Model", ["llama3", "phi3"], index=0)

    service_options = sorted(df_bill['service'].dropna().unique()) if not df_bill.empty else []
    usage_options = sorted(df_bill['usage_type'].dropna().unique()) if not df_bill.empty else []

    selected_service = None
    selected_usage = None

    if optimization_mode == "Service Deep Dive":
        selected_service = st.selectbox("Select Service", service_options or ["Amazon EC2"])
    elif optimization_mode == "Usage Type Analysis":
        selected_usage = st.selectbox("Select Usage Type", usage_options or ["EU-EBS:VolumeUsage.gp2"])

    if st.button("Generate AI Optimization Plan"):
        with st.spinner("Generating AI optimization insights..."):
            try:
                from jsontoprompt import (
                    run_cost_optimization_analysis,
                    generate_resource_type_prompt,
                    generate_usage_type_analysis_prompt,
                    call_ollama
                )

                if optimization_mode == "Overall Cost Optimization":
                    report = run_cost_optimization_analysis(data, model_name=model_choice)
                elif optimization_mode == "Service Deep Dive":
                    prompt = generate_resource_type_prompt(selected_service, df_bill, data.get('global_findings', {}))
                    report = call_ollama(prompt=prompt, model_name=model_choice, temperature=0.2)
                else:
                    prompt = generate_usage_type_analysis_prompt(df_bill, data.get('global_findings', {}), usage_type_filter=selected_usage)
                    report = call_ollama(prompt=prompt, model_name=model_choice, temperature=0.2)

                st.markdown(report)
            except Exception as e:
                st.error(f"AI Connection Error: {e}")

    # --- 6. ENGINEERING KILL-MAP (The Mapping CSV) ---
    st.header("🔗 Engineering Kill-Map & Dependency Trail")
    csv_path, df_kill = generate_dynamic_kill_map(data)
    
    if not df_kill.empty:
        st.write(f"🔍 Found **{len(df_kill)}** high-priority cleanup targets.")
        st.dataframe(df_kill, use_container_width=True)
        
        with open(csv_path, "rb") as f:
            st.download_button(
                label="📥 Download Engineering CSV (Mapping)",
                data=f,
                file_name="aws_cleanup_plan.csv",
                mime="text/csv",
                use_container_width=True
            )
    else:
        st.success("🎉 No idle resources detected!")

else:
    st.warning("No global_master_inventory.json found. Please run a Refresh.")