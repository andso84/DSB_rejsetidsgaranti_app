import os
from datetime import datetime, timezone
from supabase import create_client

def check_and_fetch_arrivals():
    supabase = create_client(os.getenv("SUPABASE_URL"), os.getenv("SUPABASE_KEY"))
    now_utc = datetime.now(timezone.utc).isoformat()

    # Find jobs where current time is within the target window
    response = (
        supabase.table("arrival_jobs")
        .select("*")
        .eq("status", "pending_fetch")
        .lte("fetch_start", now_utc)      # Window has opened (NOW >= fetch_start)
        .gte("fetch_deadline", now_utc)   # Data hasn't expired yet (NOW <= fetch_deadline)
        .execute()
    )

    jobs = response.data
    print(f"Found {len(jobs)} active tracking job(s).")

    for job in jobs:
        trip_id = job["trip_id"]
        
        # --- QUERY LIVE ARRIVAL API ---
        actual_arrival = query_live_transit_api(trip_id)
        
        if actual_arrival:
            # Save actual arrival and mark ready for downstream processing
            supabase.table("arrival_jobs").update({
                "actual_arrival": actual_arrival.isoformat(),
                "status": "ready_for_downstream"
            }).eq("id", job["id"]).execute()
            
            print(f"Successfully recorded arrival for trip {trip_id}: {actual_arrival}")

def query_live_transit_api(trip_id):
    # Dummy placeholder for live transit API / scraping logic
    return datetime.now(timezone.utc)

if __name__ == "__main__":
    check_and_fetch_arrivals()