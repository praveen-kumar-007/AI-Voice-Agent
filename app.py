# app.py
import os
from flask import Flask, request
from twilio.twiml.voice_response import VoiceResponse, Gather
from dotenv import load_dotenv
import google.generativeai as genai

# Load environment variables from a .env file in the same directory
load_dotenv()

# Initialize the Flask application
app = Flask(__name__)

# --- Google Gemini AI Configuration ---
# This block attempts to configure the Gemini API.
# If it fails, the application will print an error and exit,
# as it cannot function without the AI model.
try:
    api_key = os.getenv("GOOGLE_API_KEY")
    if not api_key:
        raise ValueError("GOOGLE_API_KEY not found in environment variables.")
    
    genai.configure(api_key=api_key)

    # Use the Gemini 2.5 Pro model.
    # Safety settings are relaxed to allow for more natural conversation.
    gemini_model = genai.GenerativeModel(
        model_name="gemini-2.5-pro", 
        safety_settings={
            'HARM_CATEGORY_HARASSMENT': 'block_none',
            'HARM_CATEGORY_HATE_SPEECH': 'block_none',
            'HARM_CATEGORY_SEXUALLY_EXPLICIT': 'block_none',
            'HARM_CATEGORY_DANGEROUS_CONTENT': 'block_none'
        }
    )
    print("✅ Google Gemini AI (2.5 Pro) configured successfully.")
except Exception as e:
    print(f"🔴 Error configuring Google Gemini AI: {e}")
    exit()

# In-memory dictionary to store ongoing conversation histories for each call.
# The key is the unique 'CallSid' from Twilio.
chat_sessions = {}

@app.route("/voice", methods=['GET', 'POST'])
def voice():
    """
    This endpoint is the main webhook that Twilio calls to start a conversation.
    It sets up the chat session and delivers the AI's opening message.
    """
    response = VoiceResponse()
    call_sid = request.values.get('CallSid')

    # Get the name and context passed from the run_caller.py script
    name = request.args.get('name', 'there')
    initial_context = request.args.get('context', 'You are a helpful AI assistant.')
    
    print(f"\n\n--- New call received: {call_sid} ---")
    print(f"Name: {name}, Context: {initial_context}")

    # The AI's opening line to start the conversation
    opening_line = f"Hi {name}, this is an AI assistant. {initial_context}"
    
    # The system prompt gives the AI its core instructions for the entire call
    system_prompt = (
        "You are a friendly and professional voice assistant. "
        "Your purpose is to carry out the task described in the user's first message. "
        "Keep your responses concise and human-like for a real-time phone call. "
        f"The person you are speaking to is named {name}."
    )

    # Start a new chat session for this specific call.
    # The history is pre-filled with the system prompt and the AI's opening line.
    chat_sessions[call_sid] = gemini_model.start_chat(history=[
        {'role': 'user', 'parts': [system_prompt]},
        {'role': 'model', 'parts': [opening_line]} 
    ])
    
    # Use <Gather> to say the opening line and immediately start listening for the user's speech.
    # The 'action' URL is where Twilio will send the transcribed speech.
    gather = Gather(input='speech', action=f'/handle_response?call_sid={call_sid}', method='POST', speechTimeout='auto')
    gather.say(opening_line, voice='Polly.Joanna-Neural')
    response.append(gather)

    # If the user doesn't respond, redirect to this same endpoint to restart.
    response.redirect(f'/voice?context={initial_context}&name={name}')

    return str(response)

@app.route("/handle_response", methods=['POST'])
def handle_response():
    """
    This endpoint handles the user's spoken input, gets a response from the AI,
    and continues the conversation.
    """
    response = VoiceResponse()
    
    call_sid = request.args.get('call_sid')
    # If the session for this call doesn't exist, end the call.
    if call_sid not in chat_sessions:
        print(f"🔴 Error: Session for CallSid {call_sid} not found.")
        response.say("Sorry, an error occurred with this call's session. Goodbye.", voice='Polly.Joanna-Neural')
        response.hangup()
        return str(response)

    # Get the transcribed text of the user's speech from Twilio's request
    user_speech = request.values.get('SpeechResult', '').strip()

    if user_speech:
        try:
            print(f"[{call_sid}] User said: '{user_speech}'")
            chat_session = chat_sessions[call_sid]
            
            # Send the user's speech to the Gemini API and get the AI's response
            gemini_response = chat_session.send_message(user_speech)
            ai_response_text = gemini_response.text.strip()
            
            print(f"[{call_sid}] AI responded: '{ai_response_text}'")
            
            # Check for keywords to gracefully end the call
            if "goodbye" in ai_response_text.lower() or "bye" in ai_response_text.lower():
                response.say(ai_response_text, voice='Polly.Joanna-Neural')
                response.hangup()
                del chat_sessions[call_sid] # Clean up the completed session
                print(f"--- Call ended and session {call_sid} cleaned up. ---")
            else:
                # Continue the conversation by gathering the user's next response
                gather = Gather(input='speech', action=f'/handle_response?call_sid={call_sid}', method='POST', speechTimeout='auto')
                gather.say(ai_response_text, voice='Polly.Joanna-Neural')
                response.append(gather)

        except Exception as e:
            print(f"🔴 Error communicating with Google Gemini API: {e}")
            response.say("My apologies, I am having a technical issue. Goodbye.", voice='Polly.Joanna-Neural')
            response.hangup()
    else:
        # If Twilio detects no speech, prompt the user to speak again.
        print(f"[{call_sid}] No user speech detected.")
        response.say("I didn't hear anything. Could you please repeat that?", voice='Polly.Joanna-Neural')
        # Re-gather after prompting
        gather = Gather(input='speech', action=f'/handle_response?call_sid={call_sid}', method='POST', speechTimeout='auto')
        response.append(gather)

    return str(response)

if __name__ == "__main__":
    # Runs the Flask app. Set debug=True for development to see detailed errors.
    # The port can be changed if 5001 is in use.
    app.run(debug=True, port=5001)


    