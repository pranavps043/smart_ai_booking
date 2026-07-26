from django.conf import settings
from twilio.rest import Client

def send_whatsapp_message(to_number, body):
    """
    Sends an outgoing WhatsApp message using Twilio.
    'to_number' should be formatted as 'whatsapp:+1234567890' or a clean number.
    """
    account_sid = getattr(settings, 'TWILIO_ACCOUNT_SID', None)
    auth_token = getattr(settings, 'TWILIO_AUTH_TOKEN', None)
    from_number = getattr(settings, 'TWILIO_WHATSAPP_NUMBER', 'whatsapp:+14155238886') # Default Twilio Sandbox number

    # Normalize to_number format for WhatsApp
    if not to_number.startswith('whatsapp:'):
        to_number = f"whatsapp:{to_number}"

    # If SID and Token are not defined, log the message to stdout and simulate success
    if not account_sid or not auth_token or account_sid == "YOUR_TWILIO_ACCOUNT_SID":
        print(f"[WhatsApp Mock Send] From: {from_number} | To: {to_number} | Message: {body}")
        return "mock_sid_123456"

    try:
        client = Client(account_sid, auth_token)
        message = client.messages.create(
            body=body,
            from_=from_number,
            to=to_number
        )
        return message.sid
    except Exception as e:
        print(f"Error sending WhatsApp message to {to_number}: {e}")
        return False


def send_whatsapp_button_message(to_number, body_text, buttons_list, friendly_name):
    """
    Sends WhatsApp Quick Reply buttons to the user.
    If Twilio credentials are not configured, it logs the buttons.
    """
    account_sid = getattr(settings, 'TWILIO_ACCOUNT_SID', None)
    auth_token = getattr(settings, 'TWILIO_AUTH_TOKEN', None)
    from_number = getattr(settings, 'TWILIO_WHATSAPP_NUMBER', 'whatsapp:+14155238886')

    if not to_number.startswith('whatsapp:'):
        to_number = f"whatsapp:{to_number}"

    # If SID and Token are not defined, log the message to stdout and simulate success
    if not account_sid or not auth_token or account_sid == "YOUR_TWILIO_ACCOUNT_SID":
        print(f"[WhatsApp Mock Buttons] To: {to_number} | Body: {body_text} | Buttons: {buttons_list}")
        return "mock_content_sid_123"

    try:
        client = Client(account_sid, auth_token)
        
        # 1. Search for existing template with friendly_name
        template_sid = None
        contents = client.content.v1.contents.list(limit=50)
        for c in contents:
            if c.friendly_name == friendly_name:
                template_sid = c.sid
                break

        # 2. If not found, create it dynamically
        if not template_sid:
            actions = []
            for idx, btn_title in enumerate(buttons_list, 1):
                actions.append({
                    "title": btn_title[:20], # WhatsApp limit is 20 chars for button title
                    "id": f"btn_{idx}"
                })
            
            content = client.content.v1.contents.create(
                friendly_name=friendly_name,
                language="en",
                types={
                    "twilio/quick-reply": {
                        "body": body_text,
                        "actions": actions
                    }
                }
            )
            template_sid = content.sid
            print(f"Created new Twilio Content Template: {friendly_name} ({template_sid})")

        # 3. Send the template message
        message = client.messages.create(
            content_sid=template_sid,
            from_=from_number,
            to=to_number
        )
        return message.sid

    except Exception as e:
        print(f"Error sending WhatsApp buttons to {to_number}: {e}")
        # Fallback to standard text message if template fails to send
        fallback_text = f"{body_text}\n\n" + "\n".join([f"{idx}. {btn}" for idx, btn in enumerate(buttons_list, 1)])
        try:
            client = Client(account_sid, auth_token)
            message = client.messages.create(
                body=fallback_text,
                from_=from_number,
                to=to_number
            )
            return message.sid
        except Exception as ex:
            print(f"Fallback send failed: {ex}")
        return False
