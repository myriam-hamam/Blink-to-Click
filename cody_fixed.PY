import cv2
from scipy.spatial import distance
import pyautogui
import numpy as np
import traceback
import pyttsx3
import threading
import queue 
import time

# --- Text-to-Speech Engine & Queue ---
tts_engine = pyttsx3.init()
tts_engine.setProperty('rate', 150)
volume = 1.0
if 0.0 <= volume <= 1.0:
    tts_engine.setProperty('volume', volume)
else:
    print("Invalid volume level. It must be between 0.0 and 1.0.")
    
speech_queue = queue.Queue()

def speech_worker():
    while True:
        try:
            text = speech_queue.get(timeout=1)
            if text is None:
                break
            tts_engine.say(text)
            tts_engine.runAndWait()
            speech_queue.task_done()
        except queue.Empty:
            continue

threading.Thread(target=speech_worker, daemon=True).start()

def speak_async(text):
    speech_queue.put(text)

# --- Eye Aspect Ratio ---
def calculate_eye_aspect_ratio(eye_points):
    try:
        vertical_A = distance.euclidean(eye_points[1], eye_points[5])
        vertical_B = distance.euclidean(eye_points[2], eye_points[4])
        horizontal_C = distance.euclidean(eye_points[0], eye_points[3])
        if horizontal_C == 0:
            return 0.0
        return (vertical_A + vertical_B) / (2.0 * horizontal_C)
    except Exception:
        return 0.0

# --- Eye Center ---
def get_eye_center(points):
    x = int(np.mean([p[0] for p in points]))
    y = int(np.mean([p[1] for p in points]))
    return x, y

# --- System Configuration ---
EAR_CLOSURE_THRESHOLD = 0.25
BLINK_FRAME_WINDOW = 2
DEBUG_MODE = False
STRONG_BLINK_EAR = 0.15
WEAK_BLINK_EAR = 0.21
MAX_EXPECTED_BLINKS = 2
GAZE_LEFT_THRESHOLD = 0.35
GAZE_RIGHT_THRESHOLD = 0.65
DWELL_FRAMES_FOR_BUTTON = 30
CLICK_COOLDOWN = 0.5

# --- State Variables ---
blink_count = 0
confirmed_blinks = 0
min_ear_during_blink = 1.0
last_blink_strength = "N/A"
dwell_counter = 0
last_click_time = 0
selected_button = None

# --- On-screen Buttons ---
buttons = [
    {"label": "LEFT CLICK", "pos": (50, 150, 200, 220), "action": lambda: pyautogui.click()},
    {"label": "DOUBLE CLICK", "pos": (250, 150, 400, 220), "action": lambda: pyautogui.doubleClick()}
]
button_hover_counter = [0] * len(buttons)
SCREEN_W, SCREEN_H = pyautogui.size()

# --- OpenCV Face Detector ---
face_cascade = cv2.CascadeClassifier(cv2.data.haarcascades + 'haarcascade_frontalface_default.xml')
eye_cascade = cv2.CascadeClassifier(cv2.data.haarcascades + 'haarcascade_eye.xml')

# --- Video Capture ---
camera = cv2.VideoCapture(0)
if not camera.isOpened():
    print("FATAL ERROR: Could not access the webcam.")
    exit()

print("Blink-to-Click System Initialized. Press ESC to quit.")
speak_async("Blink to click system initialized.")

while True:
    try:
        ret, frame = camera.read()
        if not ret or frame is None:
            continue

        h, w, _ = frame.shape
        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        
        faces = face_cascade.detectMultiScale(gray, 1.3, 5)
        
        for (x, y, fw, fh) in faces:
            roi_gray = gray[y:y+fh, x:x+fw]
            roi_color = frame[y:y+fh, x:x+fw]
            
            eyes = eye_cascade.detectMultiScale(roi_gray)
            
            # Simple blink detection based on eye count
            if len(eyes) < 2:
                blink_count += 1
                min_ear_during_blink = 0.1
            else:
                if blink_count >= BLINK_FRAME_WINDOW:
                    confirmed_blinks += 1
                    min_ear_during_blink = 0.15
                    last_blink_strength = "NORMAL"
                    
                    current_time = time.time()
                    if current_time - last_click_time > CLICK_COOLDOWN:
                        print(f">>> CONFIRMED BLINK #{confirmed_blinks} | Strength: {last_blink_strength}")
                        speak_async(f"Blink detected")
                        last_click_time = current_time

                        if selected_button is not None:
                            buttons[selected_button]["action"]()
                            speak_async(f"Clicked {buttons[selected_button]['label']}")
                            button_hover_counter[selected_button] = 0
                            selected_button = None

                        if confirmed_blinks > MAX_EXPECTED_BLINKS:
                            confirmed_blinks = 0

                blink_count = 0
                min_ear_during_blink = 1.0
            
            # Draw face rectangle
            cv2.rectangle(frame, (x, y), (x+fw, y+fh), (0, 255, 0), 2)
            
            # Draw eyes
            for (ex, ey, ew, eh) in eyes:
                cv2.rectangle(roi_color, (ex, ey), (ex+ew, ey+eh), (0, 255, 0), 2)
            
            # Display blink count
            cv2.putText(frame, f"Blinks: {confirmed_blinks}", (10, 30),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255, 0, 0), 2)

        # Draw buttons on frame
        for i, button in enumerate(buttons):
            x1, y1, x2, y2 = button["pos"]
            color = (0, 255, 0) if i == selected_button else (255, 0, 0)
            cv2.rectangle(frame, (x1, y1), (x2, y2), color, 2)
            cv2.putText(frame, button["label"], (x1, y1-10), cv2.FONT_HERSHEY_SIMPLEX, 0.5, color, 1)

        cv2.imshow("Blink-to-Click System", frame)
        if cv2.waitKey(1) & 0xFF == 27:
            break

    except Exception as e:
        print(f"Error: {e}")
        traceback.print_exc()

camera.release()
cv2.destroyAllWindows()
print("System shut down.")
