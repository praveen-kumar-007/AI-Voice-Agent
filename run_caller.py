# run_caller.py
import os
import csv
import time
from urllib.parse import urlencode
from twilio.rest import Client
from dotenv import load_dotenv

# Load environment variables from the .env file
load_dotenv()

# --- Twilio Configuration ---
# Your Account SID and Auth Token from your Twilio dashboard
account_sid = os.getenv("TWILIO_ACCOUNT_SID")
auth_token = os.getenv("TWILIO_AUTH_TOKEN")
# Your Twilio phone number (must be purchased or verified in your account)
twilio_phone_number = os.getenv("TWILIO_PHONE_NUMBER")
# This MUST be your public URL (e.g., from ngrok) that points to your app.py server
base_url = os.getenv("BASE_URL")

# Check if essential variables are loaded
if not all([account_sid, auth_token, twilio_phone_number, base_url]):
    print("🔴 Fatal Error: Missing one or more required environment variables.")
    print("Please check your .env file for: TWILIO_ACCOUNT_SID, TWILIO_AUTH_TOKEN, TWILIO_PHONE_NUMBER, BASE_URL")
    exit()

# Initialize the Twilio Client
try:
    client = Client(account_sid, auth_token)
    print("✅ Twilio Client initialized successfully.")
except Exception as e:
    print(f"🔴 Error initializing Twilio Client: {e}")
    exit()


def make_call(to_number, name, context):
    """Initiates a single outbound call using the Twilio API."""
    
    try:
        # Encode the name and context to be safely included in the URL
        query_params = urlencode({"name": name, "context": context})
        # This is the full URL that Twilio will request when the person answers the phone
        webhook_url = f"{base_url}/voice?{query_params}"

        print(f"\n📞 Initiating call to {name} at {to_number}...")
        print(f"   Webhook URL: {webhook_url}")

        # Create the call via the Twilio API
        call = client.calls.create(
            to=to_number,
            from_=twilio_phone_number,
            url=webhook_url  # Tell Twilio what URL to fetch
        )
        print(f"✅ Call initiated successfully! SID: {call.sid}")
    
    except Exception as e:
        print(f"🔴 Failed to initiate call to {to_number}: {e}")

def main():
    """Reads contacts from a CSV file and triggers a call for each row."""
    contacts_file = 'contacts.csv'
    
    try:
        print(f"Reading contacts from '{contacts_file}'...")
        with open(contacts_file, mode='r', newline='', encoding='utf-8') as file:
            # Using DictReader allows accessing columns by their header name
            reader = csv.DictReader(file)
            for row in reader:
                # Use .get() for safety in case a column is missing
                phone_number = row.get('phone_number', '').strip()
                name = row.get('name', '').strip()
                context = row.get('context', '').strip()

                # Basic validation
                if not phone_number.startswith('+'):
                    print(f"⚠️ Skipping invalid phone number for {name}: '{phone_number}'. Must be in E.164 format (e.g., +11234567890).")
                    continue
                
                if not all([name, context]):
                    print(f"⚠️ Skipping row due to missing name or context for number {phone_number}.")
                    continue
                
                make_call(phone_number, name, context)
                
                # Wait for 5 seconds between calls to avoid rate limiting
                time.sleep(5)
    
    except FileNotFoundError:
        print(f"🔴 Error: '{contacts_file}' not found. Please create this file in the same directory.")
    except Exception as e:
        print(f"🔴 An unexpected error occurred: {e}")

if __name__ == "__main__":
    main()