
import firebase_admin
from firebase_admin import auth

import firebase

# Initialize the existing Firebase connection
firebase.initialize_firebase()

if firebase.firebase_app is None:
    raise RuntimeError("Firebase initialization failed.")

# Ask which existing account should become admin
email = input("Enter the registered TAiM email: ").strip()

if not email:
    raise ValueError("Email cannot be empty.")

# Find the Firebase account
user = auth.get_user_by_email(
    email,
    app=firebase.firebase_app
)

# Preserve existing custom claims
claims = dict(user.custom_claims or {})
claims["admin"] = True

# Assign admin privileges
auth.set_custom_user_claims(
    user.uid,
    claims,
    app=firebase.firebase_app
)

print("\nSUCCESS: Admin privileges assigned.")
print("Email:", user.email)
print("UID:", user.uid)
print("Admin:", True)
