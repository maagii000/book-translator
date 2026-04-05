import sys, os
env_path = os.path.join(os.path.dirname(__file__), "..", ".env.local")
if os.path.exists(env_path):
    with open(env_path, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                k, v = line.split("=", 1)
                os.environ[k] = v

import traceback
try:
    from openai import OpenAI
    key = os.environ.get("OPENAI_API_KEY", "")
    print(f"Loaded API Key: {key[:8]}... (length: {len(key)})")
    
    client = OpenAI(api_key=key)
    response = client.chat.completions.create(
        model="gpt-4o-mini",
        messages=[{"role": "user", "content": "Test"}],
        max_tokens=5
    )
    print("Success! Response:", response.choices[0].message.content)
except Exception as e:
    print("FAILED!")
    traceback.print_exc()
