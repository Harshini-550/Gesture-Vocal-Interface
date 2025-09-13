import cv2
import numpy as np
import mediapipe as mp
import pyttsx3
import pyautogui
import time
import threading
import sounddevice as sd
import soundfile as sf
import speech_recognition as sr
import os
import sys
import re
import webbrowser
import requests
from time import strftime

# ========== TTS Setup ==========
tts_engine = pyttsx3.init(driverName='sapi5')  # Remove driverName on Linux/macOS
tts_engine.setProperty('rate', tts_engine.getProperty('rate') - 25)
voices = tts_engine.getProperty('voices')
tts_engine.setProperty('voice', voices[0].id)
tts_lock = threading.Lock()

def speak_text(text):
    print(f"[DEBUG] speak_text called with: {text}")
    if text.strip():
        with tts_lock:
            try:
                tts_engine.stop()
                tts_engine.say(text)
                tts_engine.runAndWait()
            except Exception as e:
                print(f"[TTS ERROR]: {e}")

def sofiaResponse(audio):
    print(f"[SOFIA]: {audio}")
    threading.Thread(target=speak_text, args=(audio,)).start()

# ========== Speech Recognition ==========
def myCommand():
    r = sr.Recognizer()
    fs = 44100
    duration = 5
    print("Say something...")
    try:
        audio_data = sd.rec(int(duration * fs), samplerate=fs, channels=1, dtype='int16')
        sd.wait()
        sf.write("temp.wav", audio_data, fs)
        with sr.AudioFile("temp.wav") as source:
            audio = r.record(source)
        os.remove("temp.wav")
        command = r.recognize_google(audio).lower()
        print("You said:", command)
        return command
    except sr.UnknownValueError:
        print("Sorry, I could not understand.")
        sofiaResponse("Sorry, I could not understand.")
        return myCommand()
    except sr.RequestError:
        print("Speech recognition service error")
        sofiaResponse("Speech recognition service error.")
        return ""
    except Exception as e:
        print(f"Speech error: {e}")
        sofiaResponse("Microphone error.")
        return ""

# ========== Gesture Control ==========
gesture_mode = False

def run_gesture_control():
    global gesture_mode
    cap = cv2.VideoCapture(0)
    hand_detector = mp.solutions.hands.Hands(max_num_hands=1, min_detection_confidence=0.7)
    drawing_utils = mp.solutions.drawing_utils
    screen_width, screen_height = pyautogui.size()
    left_click_down = False
    drag_started = False
    last_scroll_time = 0
    right_click_down = False

    def get_pos(landmarks, idx, width, height):
        return int(landmarks[idx].x * width), int(landmarks[idx].y * height)

    while gesture_mode:
        ret, frame = cap.read()
        if not ret:
            break
        frame = cv2.flip(frame, 1)
        h, w, _ = frame.shape
        rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        results = hand_detector.process(rgb)
        hands = results.multi_hand_landmarks

        if hands:
            for hand in hands:
                drawing_utils.draw_landmarks(frame, hand)
                lm = hand.landmark

                index_x, index_y = get_pos(lm, 8, w, h)
                thumb_x, thumb_y = get_pos(lm, 4, w, h)
                middle_x, middle_y = get_pos(lm, 12, w, h)

                pyautogui.moveTo(screen_width / w * index_x, screen_height / h * index_y)

                dist_index_thumb = abs(index_x - thumb_x) + abs(index_y - thumb_y)
                dist_middle_thumb = abs(middle_x - thumb_x) + abs(middle_y - thumb_y)
                dist_index_middle_y = index_y - middle_y

                now = time.time()

                # Left click
                if dist_index_thumb < 30:
                    if not left_click_down and not drag_started:
                        pyautogui.click(button='left')
                        left_click_down = True
                        time.sleep(0.25)
                else:
                    left_click_down = False

                # Drag
                if dist_index_thumb < 30:
                    if not drag_started:
                        pyautogui.mouseDown(button='left')
                        drag_started = True
                else:
                    if drag_started:
                        pyautogui.mouseUp(button='left')
                        drag_started = False

                # Right click
                if dist_middle_thumb < 30:
                    if not right_click_down:
                        pyautogui.click(button='right')
                        right_click_down = True
                        time.sleep(0.25)
                else:
                    right_click_down = False

                # Scroll
                if now - last_scroll_time > 0.3:
                    if abs(dist_index_middle_y) < 20:
                        pyautogui.scroll(30)
                        last_scroll_time = now
                    elif dist_index_middle_y > 80:
                        pyautogui.scroll(-30)
                        last_scroll_time = now
                    elif dist_index_middle_y < -80:
                        pyautogui.scroll(60)
                        last_scroll_time = now

        cv2.imshow("Virtual Mouse - Gesture Control", frame)
        if cv2.waitKey(1) & 0xFF == 27 or not gesture_mode:
            break

    cap.release()
    cv2.destroyAllWindows()

# ========== Assistant Controller ==========
def assistant(command):
    global gesture_mode
    if not command:
        return
    if 'launch gesture recognition' in command:
        if not gesture_mode:
            gesture_mode = True
            sofiaResponse("Starting gesture recognition now.")
            threading.Thread(target=run_gesture_control, daemon=True).start()
        else:
            sofiaResponse("Gesture recognition already running.")
    elif 'stop gesture recognition' in command:
        if gesture_mode:
            gesture_mode = False
            sofiaResponse("Stopped gesture recognition.")
        else:
            sofiaResponse("Gesture recognition is not running.")
    elif 'open reddit' in command:
        reg_ex = re.search('open reddit (.*)', command)
        url = 'https://www.reddit.com/' + ('r/' + reg_ex.group(1) if reg_ex else '')
        webbrowser.open(url)
        sofiaResponse('Reddit is open.')
    elif 'shutdown' in command:
        sofiaResponse('Bye bye Sir. Have a nice day')
        sys.exit()
    elif 'open' in command:
        reg_ex = re.search('open (.+)', command)
        if reg_ex:
            domain = reg_ex.group(1)
            webbrowser.open(f'https://www.{domain}.com')
            sofiaResponse('The website has been opened.')
    elif 'joke' in command:
        try:
            res = requests.get('https://icanhazdadjoke.com/', headers={"Accept": "application/json"})
            if res.ok:
                sofiaResponse(res.json()['joke'])
            else:
                sofiaResponse('No jokes right now.')
        except:
            sofiaResponse('No jokes right now.')
    elif 'time' in command:
        now = strftime('%H:%M')
        sofiaResponse(f'Current time is {now}')
    else:
        sofiaResponse("Sorry, I didn't understand that command.")

# ========== MAIN ==========
if __name__ == "__main__":
    sofiaResponse("Hello! I am Sofia, your voice assistant.")
    try:
        while True:
            cmd = myCommand()
            assistant(cmd)
    except KeyboardInterrupt:
        print("\n[INFO] Exiting...")
        sys.exit()
