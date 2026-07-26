import os
import json
import datetime
from django.conf import settings
from django.db.models import Q
from clinic.models import DoctorProfile, Appointment, ChatState
import google.generativeai as genai

# =====================================================================
# DATABASE TOOLS DEFINITION
# =====================================================================

def get_doctors() -> str:
    """
    Get a list of all doctors and their specializations.
    """
    docs = DoctorProfile.objects.all()
    if not docs.exists():
        return "No doctors are currently registered at the clinic."
    
    result = "Available Doctors:\n"
    for doc in docs:
        result += f"- Dr. {doc.user.first_name} (Specialization: {doc.specialization or 'General'}, Department: {doc.department or 'General'})\n"
    return result


def find_doctor_by_name(name_str):
    name_str = name_str.lower().replace('dr.', '').replace('dr', '').strip()
    doctors = DoctorProfile.objects.all()
    for doc in doctors:
        doc_name = f"{doc.user.first_name} {doc.user.last_name}".lower()
        if name_str in doc_name or name_str in doc.user.username.lower():
            return doc
    return None


def check_slot(doctor_name: str, date_str: str, time_str: str) -> str:
    """
    Checks if a time slot is available for a given doctor.
    Parameters:
    - doctor_name: The name of the doctor (e.g. 'John' or 'Arun').
    - date_str: The date in YYYY-MM-DD format (e.g. '2026-08-01').
    - time_str: The time in HH:MM or HH:MM AM/PM format (e.g. '09:00 AM' or '10:00 AM').
    Returns a string indicating whether the slot is available.
    """
    doc = find_doctor_by_name(doctor_name)
    if not doc:
        return f"Doctor '{doctor_name}' not found."
    
    try:
        # Parse date
        appt_date = datetime.datetime.strptime(date_str.strip(), "%Y-%m-%d").date()
    except ValueError:
        return "Invalid date format. Use YYYY-MM-DD."
        
    try:
        # Parse time (handle AM/PM or 24h format)
        t_str = time_str.strip().upper()
        if 'AM' in t_str or 'PM' in t_str:
            appt_time = datetime.datetime.strptime(t_str, "%I:%M %p").time()
        else:
            appt_time = datetime.datetime.strptime(t_str, "%H:%M").time()
    except ValueError:
        return "Invalid time format. Use '09:00 AM' or '10:00 AM'."

    # Check database
    booked = Appointment.objects.filter(
        doctor=doc,
        date=appt_date,
        time=appt_time
    ).exclude(status=Appointment.Status.CANCELLED).exists()
    
    if booked:
        return f"No, Dr. {doc.user.first_name} is already booked at {time_str} on {date_str}."
    return f"Yes, Dr. {doc.user.first_name} is available at {time_str} on {date_str}."


def create_booking(patient_name: str, patient_phone: str, doctor_name: str, date_str: str, time_str: str) -> str:
    """
    Books an appointment for a patient in the MySQL database.
    Parameters:
    - patient_name: The full name of the patient.
    - patient_phone: The WhatsApp phone number of the patient (e.g. 'whatsapp:+917356505407').
    - doctor_name: The name of the doctor (e.g. 'John' or 'Arun').
    - date_str: The date in YYYY-MM-DD format (e.g. '2026-08-01').
    - time_str: The time in HH:MM or HH:MM AM/PM format (e.g. '09:00 AM' or '10:00 AM').
    Returns a success confirmation string.
    """
    doc = find_doctor_by_name(doctor_name)
    if not doc:
        return f"Doctor '{doctor_name}' not found."

    try:
        appt_date = datetime.datetime.strptime(date_str.strip(), "%Y-%m-%d").date()
    except ValueError:
        return "Invalid date format. Use YYYY-MM-DD."
        
    try:
        t_str = time_str.strip().upper()
        if 'AM' in t_str or 'PM' in t_str:
            appt_time = datetime.datetime.strptime(t_str, "%I:%M %p").time()
        else:
            appt_time = datetime.datetime.strptime(t_str, "%H:%M").time()
    except ValueError:
        return "Invalid time format. Use '09:00 AM' or '10:00 AM'."

    # Double-check availability
    booked = Appointment.objects.filter(
        doctor=doc,
        date=appt_date,
        time=appt_time
    ).exclude(status=Appointment.Status.CANCELLED).exists()
    
    if booked:
        return f"Cannot book: Dr. {doc.user.first_name} is already booked at {time_str} on {date_str}."

    # Create appointment
    appt = Appointment.objects.create(
        patient_name=patient_name,
        patient_phone=patient_phone,
        doctor=doc,
        date=appt_date,
        time=appt_time,
        status=Appointment.Status.PENDING,
        source=Appointment.Source.WHATSAPP,
        notes="Booked via Gemini AI chatbot."
    )
    return (
        f"Success! Appointment created. Details: ID={appt.id}, Patient={patient_name}, "
        f"Doctor=Dr. {doc.user.first_name}, Date={date_str}, Time={time_str}, Status=Pending Confirmation."
    )


def get_active_bookings(patient_phone: str) -> str:
    """
    Get a list of all active (non-cancelled) bookings associated with the patient's phone number.
    Parameters:
    - patient_phone: The WhatsApp phone number of the patient.
    """
    appts = Appointment.objects.filter(
        Q(patient_phone=patient_phone) | 
        Q(patient_phone=patient_phone.replace('whatsapp:', ''))
    ).exclude(status=Appointment.Status.CANCELLED).order_by('-date', '-time')[:5]

    if not appts.exists():
        return "No active appointments found."
        
    result = "Active Appointments:\n"
    for appt in appts:
        result += f"- ID {appt.id}: Date={appt.date}, Time={appt.time.strftime('%I:%M %p')}, Doctor=Dr. {appt.doctor.user.first_name}, Status={appt.status}\n"
    return result


def cancel_booking(appointment_id: int) -> str:
    """
    Cancels an existing appointment using its ID.
    Parameters:
    - appointment_id: The numeric ID of the appointment.
    """
    try:
        appt = Appointment.objects.get(id=int(appointment_id))
        if appt.status == Appointment.Status.CANCELLED:
            return f"Appointment with ID {appointment_id} is already cancelled."
        
        appt.status = Appointment.Status.CANCELLED
        appt.save()
        return f"Success: Appointment ID {appointment_id} has been cancelled."
    except Appointment.DoesNotExist:
        return f"Error: Appointment with ID {appointment_id} not found."
    except ValueError:
        return "Error: Invalid appointment ID format."

# =====================================================================
# AGENT EXECUTION LOOP
# =====================================================================

SYSTEM_INSTRUCTION = (
    "You are CareLink, a polite and professional AI receptionist for ABC Clinic.\n"
    "Your job is to assist patients with booking or cancelling appointments via WhatsApp.\n"
    "When helping a user:\n"
    "1. You must get the patient's full name, preferred doctor, date (YYYY-MM-DD), and slot (e.g. 09:00 AM or 10:00 AM).\n"
    "2. Always check availability using 'check_slot' before finalizing any booking.\n"
    "3. Once slot is confirmed free, call 'create_booking' to book it.\n"
    "4. For cancellation, ask for their active bookings using 'get_active_bookings', then call 'cancel_booking' with the ID they select.\n"
    "5. Keep responses concise, friendly, and under 3-4 sentences where possible since this is WhatsApp.\n"
    "6. If the user greets you (e.g. 'Hi'), reply with a welcome message and ask how you can help them (list services: booking or cancellation)."
)

def run_ai_agent(chat_state: ChatState, user_message: str) -> str:
    """
    Executes the Gemini AI agent loop. Handles fallback if API credentials are not set.
    """
    api_key = getattr(settings, 'GEMINI_API_KEY', None) or os.environ.get('GEMINI_API_KEY')
    phone = chat_state.phone_number

    # Fallback to rules-based Mock Agent if API key is not configured
    if not api_key or api_key == "YOUR_GEMINI_API_KEY":
        return mock_agent_fallback(chat_state, user_message)

    try:
        # Configure Gemini
        genai.configure(api_key=api_key)
        
        # Initialize Gemini Model with tools
        model = genai.GenerativeModel(
            model_name='gemini-3.5-flash',
            system_instruction=SYSTEM_INSTRUCTION,
            tools=[get_doctors, check_slot, create_booking, get_active_bookings, cancel_booking]
        )

        # Deserialize chat history
        history = []
        if chat_state.history:
            try:
                raw_history = json.loads(chat_state.history)
                for msg in raw_history:
                    history.append({
                        'role': msg['role'],
                        'parts': msg['parts']
                    })
            except Exception:
                history = []

        # Start chat with history and automatic function calling
        chat = model.start_chat(history=history, enable_automatic_function_calling=True)
        
        # Send user message
        # We supply the phone number inside the prompt context if needed
        full_prompt = f"[User Phone: {phone}]\n\n{user_message}"
        response = chat.send_message(full_prompt)
        reply_text = response.text

        # Serialize history (excluding tool structures for simplicity and size)
        updated_history = []
        for message in chat.history:
            text_parts = [part.text for part in message.parts if part.text]
            if text_parts:
                updated_history.append({
                    'role': message.role,
                    'parts': text_parts
                })
        
        chat_state.history = json.dumps(updated_history[:40]) # Cap history size
        chat_state.save()

        return reply_text

    except Exception as e:
        print(f"Gemini API Error: {e}")
        return mock_agent_fallback(chat_state, user_message)


def mock_agent_fallback(chat_state: ChatState, user_message: str) -> str:
    """
    A rules-based fallback chatbot in case the Gemini API Key is missing or encounters errors.
    """
    lower_body = user_message.lower().strip()
    
    if "doctor" in lower_body:
        return get_doctors()
        
    if "cancel" in lower_body:
        bookings = get_active_bookings(chat_state.phone_number)
        return f"To cancel an appointment, please log into your patient portal or send the appointment ID to cancel. Here are your current active bookings:\n\n{bookings}"

    # Check if a custom key was actually configured
    api_key = getattr(settings, 'GEMINI_API_KEY', None)
    if api_key and api_key != "YOUR_GEMINI_API_KEY":
        return (
            "I'm sorry, ABC Clinic's AI assistant is temporarily experiencing high traffic (free tier quota limits reached). "
            "Please try again in a few minutes, or type 'doctors' to see our list of available specialists!"
        )

    return (
        "Welcome to ABC Clinic (CareLink AI Fallback mode).\n\n"
        "To get started, please supply your Gemini API key in `settings.py` so I can talk to you using AI! In the meantime, you can ask me to:\n"
        "- Show 'doctors' list.\n"
        "- Show my 'cancel' bookings."
    )
