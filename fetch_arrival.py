import os
from datetime import datetime, timezone
from supabase import create_client
import asyncio
from mcp import Client
from pprint import pprint
import json

async def check_and_fetch_arrivals():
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
        actual_arrival = await query_live_transit_api(trip_id)
        
        if actual_arrival:
            # Save actual arrival and mark ready for downstream processing
            supabase.table("arrival_jobs").update({
                "actual_arrival": actual_arrival.isoformat(),
                "status": "ready_for_downstream"
            }).eq("id", job["id"]).execute()
            
            print(f"Successfully recorded arrival for trip {trip_id}: {actual_arrival}")

async def query_live_transit_api(trip_id):

    async with Client("https://mcp.pendleren.dk/") as client:

        result = await client.call_tool(
            "search_departures",
            {
                "from_station": "Odense St.",
                "to_station": "København H",
                "date": "2026-11-23",
                "from_time": "11:57"
            }
        )
        
        if result.is_error:
            raise RuntimeError(f"Error calling tool: {result.content}")
        
        # Prefer the structured data, if available, otherwise fall back to the raw text output
        if result.structured_content is not None:
            data = result.structured_content
        else:
            data = json.loads(result.content[0].text)

        
        pprint(data.get("departures", [{}])[0])  # Print the first departure in a pretty format
    return datetime.now(timezone.utc)

if __name__ == "__main__":
    asyncio.run(check_and_fetch_arrivals())