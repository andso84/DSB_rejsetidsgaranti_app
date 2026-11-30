import streamlit as st
from datetime import datetime, timedelta
from supabase import create_client

# 1. Parse receipt email in Streamlit
estimated_arrival = datetime(2026, 10, 15, 14, 30) # Example: Oct 15, 14:30

supabase = create_client(
    st.secrets["SUPABASE_URL"],
    st.secrets["SUPABASE_SECRET_KEY"]
)

import streamlit as st
from verify_setup import run_verification

with st.expander("Diagnostics: Test Supabase Connection & Schema"):
    if st.button("Run DB Health Check"):
        try:
            run_verification()
            st.success("Streamlit Cloud -> Supabase connection and all 14 columns verified!")
        except Exception as e:
            st.error(f"Verification failed: {e}")

# 2. Calculate target retrieval window
fetch_start = estimated_arrival + timedelta(minutes=90)  # Start checking at +90m
fetch_deadline = estimated_arrival + timedelta(minutes=115) # Must fetch before +120m deletion

st.write(f"Estimated Arrival: **{estimated_arrival.strftime('%Y-%m-%d %H:%M')}**")
st.write(f"Target Retrieval Window: **{fetch_start.strftime('%H:%M')} - {fetch_deadline.strftime('%H:%M')}**")

if st.button("Queue Tracking Job"):
    job_data = {
        "user_id": "user_123",
        "trip_id": "ICE_1234",
        "estimated_arrival": estimated_arrival.isoformat(),
        "fetch_start": fetch_start.isoformat(),
        "fetch_deadline": fetch_deadline.isoformat(),
        "status": "pending_fetch"
    }
    
    supabase.table("arrival_jobs").insert(job_data).execute()
    st.success("Job queued! The system will automatically retrieve arrival data during the target window.")