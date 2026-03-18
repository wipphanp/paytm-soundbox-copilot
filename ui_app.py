import streamlit as st
import os
import threading
import time
from dotenv import load_dotenv
from agent_orchestrator import app as agent_app
from voice_ux import VoiceUX
from langchain_core.messages import HumanMessage
import uvicorn
from mock_arms_api import app as api_app

# Load env variables
load_dotenv()

# Streamlit Page Config
st.set_page_config(page_title="Paytm Soundbox Copilot", page_icon="🔊", layout="wide")

# Backend runner
def run_backend():
    uvicorn.run(api_app, host="0.0.0.0", port=8000)

# Initialize backend in a separate thread
if 'backend_started' not in st.session_state:
    api_thread = threading.Thread(target=run_backend, daemon=True)
    api_thread.start()
    st.session_state['backend_started'] = True
    time.sleep(2)

# Voice UX Wrapper
@st.cache_resource
def get_voice_ux():
    return VoiceUX()

# Agent call wrapper
def get_agent_response(query_text):
    inputs = {"messages": [HumanMessage(content=query_text)]}
    result = agent_app.invoke(inputs)
    return result.get("final_response", "Maaf kijiye, main samajh nahi paya.")

# Sidebar for Diagnostics & Fallback
with st.sidebar:
    st.title("🛠️ Diagnostics & Fallback")
    ux = get_voice_ux()
    devices = ux.get_audio_devices()
    
    st.subheader("🎤 Microphone Check")
    if devices:
        st.success(f"Detected {len(devices)} microphones.")
        if st.button("🔊 Test Mic (2s)"):
            status_placeholder.warning("🔴 Testing Mic... Speak now!")
            test_path = ux.record_audio(duration=2)
            if test_path:
                st.audio(test_path)
                st.success("Playback your test above. If it's silent, check your system mic.")
            else:
                st.error("Failed to record test audio.")
    else:
        st.error("No microphones detected!")
    
    st.markdown("---")
    st.subheader("📁 Audio File Upload (Fail-safe)")
    uploaded_file = st.file_uploader("Upload a .wav file with your query:", type=["wav"])
    if uploaded_file is not None:
        # Save to temp
        current_dir = os.path.dirname(os.path.abspath(__file__))
        audio_path = os.path.join(current_dir, "uploaded_query.wav")
        with open(audio_path, "wb") as f:
            f.write(uploaded_file.getbuffer())
        
        if st.button("Process Uploaded File"):
            status_placeholder.info("⚙️ Processing uploaded file...")
            query_text = ux.stt(audio_path)
            if "Maaf kijiye" not in query_text:
                status_placeholder.success(f"Recognized: {query_text}")
                response_text = get_agent_response(query_text)
                st.session_state['chat_history'].insert(0, {"query": query_text, "response": response_text})
                
                # Generate response audio
                response_audio = ux.tts(response_text)
                if response_audio:
                    st.audio(response_audio, autoplay=True)
                st.rerun()
            else:
                st.error(query_text)

    st.markdown("---")
    st.subheader("⌨️ Text Fallback")
    manual_query = st.text_input("Type your question here if voice fails:")
    if st.button("Submit Text"):
        if manual_query:
            response = get_agent_response(manual_query)
            if 'chat_history' not in st.session_state:
                st.session_state['chat_history'] = []
            st.session_state['chat_history'].insert(0, {"query": manual_query, "response": response})
            
            # Generate response audio
            response_audio = ux.tts(response)
            if response_audio:
                st.audio(response_audio, autoplay=True)
            st.rerun()

# Main UI
st.title("🔊 Paytm Soundbox Copilot")
st.markdown("---")

if 'chat_history' not in st.session_state:
    st.session_state['chat_history'] = []

# Status Indicator
status_placeholder = st.empty()
status_placeholder.info("Ready! Click the button below and say 'Hello Paytm' followed by your question...")

# Action Button
col1, col2 = st.columns([1, 4])
with col1:
    if st.button("🎙️ Hello Paytm (Speak)", type="primary", use_container_width=True):
        ux = get_voice_ux()
        status_placeholder.warning("🔴 Recording... Please speak clearly.")
        audio_path = ux.record_audio(duration=7)
        
        if audio_path:
            # Show the audio player so the user can verify their recording
            st.audio(audio_path) 
            status_placeholder.info("⚙️ Processing your voice...")
            query_text = ux.stt(audio_path)
            
            if "Maaf kijiye" not in query_text:
                status_placeholder.success(f"Recognized: {query_text}")
                response_text = get_agent_response(query_text)
                st.session_state['chat_history'].insert(0, {"query": query_text, "response": response_text})
                
                # Generate response audio
                response_audio = ux.tts(response_text)
                if response_audio:
                    st.audio(response_audio, autoplay=True)
            else:
                status_placeholder.error(query_text)
        else:
            status_placeholder.error("Microphone error! Try using the Text Fallback in the sidebar.")

# Display Chat History
st.subheader("📝 Conversation History")
for chat in st.session_state['chat_history']:
    with st.container():
        st.markdown(f"**Shopkeeper:** {chat['query']}")
        st.markdown(f"**Copilot:** {chat['response']}")
        st.markdown("---")

st.caption("Powered by LangGraph, Groq (Llama 3.3), and Whisper.")
