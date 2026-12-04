import json
import os

import firebase_admin
from firebase_admin import credentials, firestore

from config import Config


firebase_app = None
db = None


def initialize_firebase():
    global firebase_app, db

    if firebase_app is not None:
        return db

    if not Config.FIREBASE_PROJECT_ID:
        print("Firebase is not configured. Running without Firestore.")
        return None

    if not firebase_admin._apps:
        service_account_json = os.getenv("FIREBASE_SERVICE_ACCOUNT_JSON", "").strip()
        if service_account_json:
            try:
                service_account_info = json.loads(service_account_json)
                if not isinstance(service_account_info, dict):
                    raise ValueError("Firebase service-account JSON must be an object.")
                credential = credentials.Certificate(service_account_info)
            except (ValueError, TypeError, json.JSONDecodeError):
                print("Firebase service-account environment variable is invalid JSON.")
                return None
        else:
            credential_path = Config.BASE_DIR / "keys" / "serviceAccount.json"
            if not credential_path.exists():
                print("Firebase service account key not found. Set FIREBASE_SERVICE_ACCOUNT_JSON on the host.")
                return None
            credential = credentials.Certificate(str(credential_path))

        firebase_app = firebase_admin.initialize_app(
            credential,
            {
                "projectId": Config.FIREBASE_PROJECT_ID
            }
        )
    else:
        firebase_app = firebase_admin.get_app()

    db = firestore.client(app=firebase_app)

    print("Firebase connected successfully.")

    return db