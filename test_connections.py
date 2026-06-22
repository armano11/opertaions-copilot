"""Quick connection test for all API keys."""

import os
import sys

# Force UTF-8 output on Windows
sys.stdout.reconfigure(encoding="utf-8")

from dotenv import load_dotenv
load_dotenv()

print("=" * 60)
print("  OPERATIONS COPILOT - CONNECTION TEST")
print("=" * 60)

# -- Test 1: NVIDIA NIM ---------------------------------------------------
print("\n[1/2] Testing NVIDIA NIM API...")
try:
    from openai import OpenAI

    client = OpenAI(
        api_key=os.getenv("NVIDIA_API_KEY"),
        base_url=os.getenv("NVIDIA_BASE_URL"),
    )
    response = client.chat.completions.create(
        model=os.getenv("NVIDIA_MODEL_NAME", "meta/llama-3.1-8b-instruct"),
        messages=[{"role": "user", "content": "Say OK"}],
        max_tokens=5,
        temperature=0.0,
    )
    reply = response.choices[0].message.content.strip()
    print(f"  [PASS] NVIDIA NIM connected successfully!")
    print(f"         Model:    {response.model}")
    print(f"         Response: \"{reply}\"")
except Exception as e:
    print(f"  [FAIL] NVIDIA NIM error: {e}")

# -- Test 2: Supabase -----------------------------------------------------
print("\n[2/2] Testing Supabase connection...")
url = os.getenv("SUPABASE_URL", "")
key = os.getenv("SUPABASE_SERVICE_ROLE_KEY", "")

if not url or not key:
    print("  [SKIP] Supabase: URL or Key is empty")
else:
    try:
        from supabase import create_client

        sb = create_client(url, key)
        result = sb.table("_dummy_health_check_").select("*").limit(1).execute()
        print(f"  [PASS] Supabase connected!")
        print(f"         URL: {url}")
    except Exception as e:
        err_str = str(e)
        if any(kw in err_str for kw in ["relation", "does not exist", "404", "Not Found", "42P01", "PGRST"]):
            print(f"  [PASS] Supabase connected! (auth valid - dummy table not found as expected)")
            print(f"         URL: {url}")
        elif any(kw in err_str for kw in ["Invalid API key", "401", "Unauthorized", "403"]):
            print(f"  [FAIL] Supabase: Invalid API key or Unauthorized")
        else:
            print(f"  [FAIL] Supabase error: {e}")

print("\n" + "=" * 60)
print("  TEST COMPLETE")
print("=" * 60)
