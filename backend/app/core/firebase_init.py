import os
import json
import firebase_admin
from firebase_admin import credentials

from pathlib import Path

# Path to the service account key file
CREDENTIALS_FILE = str(Path(__file__).parents[2] / "firebase_credentials.json")

def initialize_firebase():
    if not firebase_admin._apps:
        firebase_creds_json = os.getenv("FIREBASE_CREDENTIALS_JSON")
        if firebase_creds_json:
            try:
                cred_dict = json.loads(firebase_creds_json)
                cred = credentials.Certificate(cred_dict)
                firebase_admin.initialize_app(cred)
                print("Firebase initialized from environment variable")
                return
            except Exception as e:
                print(f"Error initializing Firebase from env var: {e}")
        if os.path.exists(CREDENTIALS_FILE):
            try:
                cred = credentials.Certificate(CREDENTIALS_FILE)
                firebase_admin.initialize_app(cred)
                print(f"Firebase initialized with {CREDENTIALS_FILE}")
            except Exception as e:
                print(f"Error initializing Firebase: {e}")
        else:
            print(f"Warning: {CREDENTIALS_FILE} not found and FIREBASE_CREDENTIALS_JSON not set. Firebase not initialized.")
    if not firebase_admin._apps:
        raise ValueError("Failed to initialize Firebase. Ensure FIREBASE_CREDENTIALS_JSON environment variable is set or firebase_credentials.json file exists.")