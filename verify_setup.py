import os
import tomllib
from datetime import datetime, timedelta, timezone
from pathlib import Path
from supabase import create_client

EXPECTED_COLUMNS = {
    "id",
    "user_id",
    "train_number",
    "order_number",
    "origin_station",
    "destination_station",
    "planned_departure",
    "scheduled_arrival",
    "expires_at",
    "actual_arrival",
    "delay_minutes",
    "status",
    "retry_count",
    "created_at",
}


def load_credentials() -> tuple[str, str, str]:
    """Loads SUPABASE_URL and SUPABASE_SECRET_KEY from env vars (GitHub) or secrets.toml (Streamlit)."""
    if "SUPABASE_URL" in os.environ and "SUPABASE_SECRET_KEY" in os.environ:
        return os.environ["SUPABASE_URL"], os.environ["SUPABASE_SECRET_KEY"], "Environment Variables (GitHub Actions)"

    secrets_path = Path(".streamlit/secrets.toml")
    if secrets_path.exists():
        with secrets_path.open("rb") as f:
            secrets = tomllib.load(f)
        return secrets["SUPABASE_URL"], secrets["SUPABASE_SECRET_KEY"], ".streamlit/secrets.toml (Streamlit)"

    raise RuntimeError("Missing SUPABASE_URL and SUPABASE_SECRET_KEY in both environment and .streamlit/secrets.toml")


def run_verification():
    url, key, source = load_credentials()
    print(f"1. Credentials loaded from: {source}")
    print(f"   Key prefix check: {'OK (sb_secret_...)' if key.startswith('sb_secret_') else 'WARNING (not sb_secret_)'}")

    supabase = create_client(url, key)
    now = datetime.now(timezone.utc)

    # Full test payload exercising every writable column
    test_payload = {
        "user_id": "healthcheck@test.local",
        "train_number": "IC 9999",
        "order_number": "TEST-000000",
        "origin_station": "Odense St.",
        "destination_station": "København H",
        "planned_departure": (now - timedelta(hours=2)).isoformat(),
        "scheduled_arrival": now.isoformat(),
        "expires_at": (now + timedelta(hours=47)).isoformat(),
        "actual_arrival": (now + timedelta(minutes=35)).isoformat(),
        "delay_minutes": 35,
        "status": "healthcheck_test",
        "retry_count": 0,
    }

    inserted_id = None
    try:
        # 2. Test INSERT (verifies write permissions + every writable column name/type)
        insert_res = supabase.table("trip_claims").insert(test_payload).execute()
        inserted_row = insert_res.data[0]
        inserted_id = inserted_row["id"]
        print(f"2. INSERT succeeded (row id={inserted_id}).")

        # 3. Verify all expected columns exist in the returned row
        actual_columns = set(inserted_row.keys())
        missing = EXPECTED_COLUMNS - actual_columns
        extra = actual_columns - EXPECTED_COLUMNS

        if missing:
            raise AssertionError(f"Missing columns in Supabase table: {sorted(missing)}")
        if extra:
            print(f"   Note: Extra columns present in table: {sorted(extra)}")
        print(f"3. Column schema check passed ({len(EXPECTED_COLUMNS)}/{len(EXPECTED_COLUMNS)} columns matched).")

        # 4. Test SELECT & UPDATE
        supabase.table("trip_claims").update({"retry_count": 1}).eq("id", inserted_id).execute()
        print("4. UPDATE succeeded.")

    finally:
        # 5. Clean up test row even if an assertion failed
        if inserted_id is not None:
            supabase.table("trip_claims").delete().eq("id", inserted_id).execute()
            print(f"5. DELETE cleanup succeeded (removed test row id={inserted_id}).")

    print("\nALL CHECKS PASSED: Database connection, permissions, and column names are valid.")


if __name__ == "__main__":
    run_verification()