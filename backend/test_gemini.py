from google import genai
import os
from dotenv import load_dotenv

load_dotenv(override=True)

api_key = os.getenv("GOOGLE_API_KEY")
print(f"API Key present: {bool(api_key)}")
# obscure key for logs
if api_key:
    print(f"API Key start: {api_key[:5]}...")

client = genai.Client(api_key=api_key)

try:
    print("Testing gemini-1.5-flash...")
    response = client.models.generate_content(
        model='gemini-1.5-flash',
        contents="Hello"
    )
    print("Success with gemini-1.5-flash!")
    print(response.text)
except Exception as e:
    print(f"Error with gemini-1.5-flash: {e}")
    
    try:
        print("\nRetrying with gemini-2.5-flash...")
        response = client.models.generate_content(
            model='gemini-2.5-flash',
            contents="Hello"
        )
        print("Success with gemini-2.5-flash!")
        print(response.text)
    except Exception as e2:
        print(f"Error with gemini-2.5-flash: {e2}")
