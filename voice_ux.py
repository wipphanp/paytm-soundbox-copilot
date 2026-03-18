import os
import whisper
import numpy as np
import time
from typing import Callable, List, Dict
import speech_recognition as sr
import sounddevice as sd
from gtts import gTTS
import tempfile
import torch
import noisereduce as nr
import librosa

class VoiceUX:
    def __init__(self, porcupine_api_key: str = None, model_name: str = "small"):
        print(f"Loading Whisper model '{model_name}' on CPU...")
        self.whisper_model = whisper.load_model(model_name, device="cpu")
        self.recognizer = sr.Recognizer()
        self.recognizer.energy_threshold = 300
        self.recognizer.dynamic_energy_threshold = True
        # Enhanced Prompt for Kirana Store context
        self.transcribe_prompt = (
            "Paytm Soundbox, merchant payments, transaction history, order details, commerce, "
            "Kirana shop, Udhaari, Galla, Kamai, Maal, Stock, Chini, Chawal, Dudh, Amul, "
            "Aashirvaad Atta, Maggi, Kurkure, Biscuits, Sabun, UPI payment, settlement, bank transfer, "
            "Hinglish, Hindi, English"
        )

    def get_audio_devices(self) -> List[Dict]:
        devices = []
        try:
            device_info = sd.query_devices()
            for i, dev in enumerate(device_info):
                if dev['max_input_channels'] > 0:
                    devices.append({"id": i, "name": dev['name']})
        except Exception as e:
            print(f"Error listing devices: {e}")
        return devices

    def listen_for_wake_word(self):
        return True

    def record_audio(self, duration: int = 5):
        print(f"Recording for {duration} seconds...")
        current_dir = os.path.dirname(os.path.abspath(__file__))
        audio_path = os.path.join(current_dir, "temp_query.wav")
        
        try:
            import sounddevice as sd
            import scipy.io.wavfile as wavfile
            
            fs = 16000  # Sample rate
            print("Listening (sounddevice)...")
            recording = sd.rec(int(duration * fs), samplerate=fs, channels=1, dtype='int16')
            sd.wait()  # Wait until recording is finished
            print("Recording finished.")
            
            wavfile.write(audio_path, fs, recording)
            return audio_path
        except Exception as e:
            print(f"Sounddevice Recording Error: {e}")
            # Fallback to SpeechRecognition if sounddevice fails
            try:
                with sr.Microphone() as source:
                    print("Adjusting for ambient noise (fallback)...")
                    self.recognizer.adjust_for_ambient_noise(source, duration=0.5)
                    print("Listening (fallback)...")
                    audio = self.recognizer.listen(source, timeout=duration, phrase_time_limit=duration)
                    
                    with open(audio_path, "wb") as f:
                        f.write(audio.get_wav_data())
                return audio_path
            except Exception as fe:
                print(f"Fallback Recording Error: {fe}")
                return None

    def stt(self, audio_path: str):
        if not audio_path or not os.path.exists(audio_path):
            return "Maaf kijiye, audio record nahi ho paya."
            
        print(f"Converting speech to text using OpenAI-Whisper (File: {audio_path})...")
        try:
            # 1. Load audio with librosa for better processing
            audio_data, sr_orig = librosa.load(audio_path, sr=16000)
            
            # 2. Optimized Noise Reduction (reduce decrease for speed)
            print("Reducing background noise (optimized)...")
            reduced_noise = nr.reduce_noise(y=audio_data, sr=16000, prop_decrease=0.5, n_jobs=1)
            
            # 3. Normalization
            normalized_audio = librosa.util.normalize(reduced_noise)
            
            # 4. Transcribe with speed-optimized parameters
            print("Transcribing with speed-optimized Whisper parameters...")
            result = self.whisper_model.transcribe(
                normalized_audio, 
                language="hi", 
                fp16=False, 
                initial_prompt=self.transcribe_prompt,
                beam_size=1,     # Reduced for speed (1 is fastest)
                best_of=1        # Reduced for speed (1 is fastest)
            )
            
            text = result.get("text", "").strip()
            print(f"Whisper raw output: {text}")
            
            if not text:
                return "Maaf kijiye, kuch sunaai nahi diya."
            return text
        except Exception as e:
            print(f"STT Error: {e}")
            return "Maaf kijiye, audio samajhne mein dikkat ho rahi hai."

    def tts(self, text: str):
        print(f"Generating TTS for: {text}")
        try:
            lang = 'hi' if any('\u0900' <= c <= '\u097F' for c in text) else 'en'
            tts = gTTS(text=text, lang=lang)
            
            current_dir = os.path.dirname(os.path.abspath(__file__))
            temp_filename = os.path.join(current_dir, "response.mp3")
            tts.save(temp_filename)
            
            # For server-side playback (optional, keep for main.py)
            try:
                import pygame
                pygame.mixer.init()
                pygame.mixer.music.load(temp_filename)
                pygame.mixer.music.play()
                while pygame.mixer.music.get_busy():
                    pygame.time.Clock().tick(10)
                pygame.mixer.quit()
            except Exception as pe:
                print(f"Playback Error (ignore if in UI): {pe}")
                
            return temp_filename
        except Exception as e:
            print(f"TTS Error: {e}")
            return None

    def run_loop(self, agent_callback: Callable):
        print("Voice loop started. Say something (or wait for automatic trigger)...")
        while True:
            try:
                # Wait for wake word
                if self.listen_for_wake_word():
                    # Record
                    audio_path = self.record_audio()
                    if audio_path:
                        # STT
                        query_text = self.stt(audio_path)
                        print(f"User: {query_text}")
                        
                        if "Maaf kijiye" not in query_text:
                            # Agent
                            response_text = agent_callback(query_text)
                            print(f"Copilot: {response_text}")
                            
                            # TTS
                            self.tts(response_text)
                        else:
                            print(f"Skipping: {query_text}")
            except KeyboardInterrupt:
                print("Stopping voice loop...")
                break
            except Exception as e:
                print(f"Error in voice loop: {e}")
                time.sleep(1)
