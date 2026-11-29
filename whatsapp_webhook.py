
import os
import hashlib
import hmac
import requests

from fastapi import FastAPI, Request, HTTPException
from fastapi.responses import PlainTextResponse
from dotenv import load_dotenv

load_dotenv()

app = FastAPI(title="Voice First Agri Assistant - WhatsApp API")

ACCESS_TOKEN = os.getenv("WHATSAPP_ACCESS_TOKEN")
PHONE_NUMBER_ID = os.getenv("WHATSAPP_PHONE_NUMBER_ID")
VERIFY_TOKEN = os.getenv("WHATSAPP_VERIFY_TOKEN")
APP_SECRET = os.getenv("META_APP_SECRET")
API_VERSION = os.getenv("GRAPH_API_VERSION", "v25.0")

# Check configuration
if not all([ACCESS_TOKEN, PHONE_NUMBER_ID, VERIFY_TOKEN]):
    raise RuntimeError("Missing WhatsApp credentials in .env file")


# Verify incoming webhook signature
def verify_signature(payload: bytes, signature: str | None) -> bool:
    if not APP_SECRET:
        print("ERROR: META_APP_SECRET is missing.")
        return False

    if not signature or not signature.startswith("sha256="):
        return False

    expected = hmac.new(
        APP_SECRET.encode("utf-8"),
        payload,
        hashlib.sha256
    ).hexdigest()

    return hmac.compare_digest(
        expected,
        signature.removeprefix("sha256=")
    )


# Send WhatsApp text message
def send_whatsapp_message(recipient: str, message: str):

    url = (
        f"https://graph.facebook.com/"
        f"{API_VERSION}/{PHONE_NUMBER_ID}/messages"
    )

    headers = {
        "Authorization": f"Bearer {ACCESS_TOKEN}",
        "Content-Type": "application/json"
    }

    payload = {
        "messaging_product": "whatsapp",
        "recipient_type": "individual",
        "to": recipient,
        "type": "text",
        "text": {
            "preview_url": False,
            "body": message
        }
    }

    response = requests.post(
        url,
        headers=headers,
        json=payload,
        timeout=30
    )

    # Print Meta's actual error details
    if not response.ok:
        print("\n========== WHATSAPP API ERROR ==========")
        print("HTTP Status:", response.status_code)
        print("Meta Response:", response.text)
        print("========================================\n")

        response.raise_for_status()

    print("WhatsApp message sent successfully!")
    print("Meta Response:", response.json())

    return response.json()


# Verify Meta webhook
@app.get("/webhook")
async def verify_webhook(request: Request):

    mode = request.query_params.get("hub.mode")
    token = request.query_params.get("hub.verify_token")
    challenge = request.query_params.get("hub.challenge")

    if mode == "subscribe" and token == VERIFY_TOKEN and challenge:
        print("Meta webhook verification successful.")
        return PlainTextResponse(challenge)

    raise HTTPException(
        status_code=403,
        detail="Webhook verification failed"
    )


# Receive incoming WhatsApp messages
@app.post("/webhook")
async def receive_webhook(request: Request):

    body = await request.body()

    signature = request.headers.get("X-Hub-Signature-256")

    if not verify_signature(body, signature):
        raise HTTPException(
            status_code=401,
            detail="Invalid webhook signature"
        )

    data = await request.json()

    if data.get("object") != "whatsapp_business_account":
        return {"status": "ignored"}

    for entry in data.get("entry", []):

        for change in entry.get("changes", []):

            value = change.get("value", {})

            # Ignore status updates and process only messages
            for message in value.get("messages", []):

                sender = message.get("from")
                message_type = message.get("type")

                if not sender:
                    continue

                print("\n========== INCOMING MESSAGE ==========")
                print("Sender:", sender)
                print("Message type:", message_type)

                if message_type == "text":

                    incoming_text = message.get(
                        "text", {}
                    ).get("body", "")

                    print("Message:", incoming_text)

                    reply = (
                        "Namaste! Welcome to Voice First Agricultural "
                        "Assistant. Your message was received successfully. "
                        "Our agricultural services are being connected."
                    )

                    try:
                        send_whatsapp_message(sender, reply)

                    except requests.RequestException as error:
                        print("WhatsApp reply failed:", error)

                    except Exception as error:
                        print("Unexpected reply error:", error)

                else:
                    print(
                        "Unsupported message type:",
                        message_type
                    )

                print("======================================\n")

    return {"status": "received"}


# Health check
@app.get("/")
def home():

    return {
        "project": "Voice First Agricultural Assistant",
        "whatsapp_webhook": "running"
    }
