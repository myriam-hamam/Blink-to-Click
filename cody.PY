import cv2
import numpy as np
import pyautogui
from scipy.spatial import distance
import pyttsx3
import threading
import queue
import time
import mediapipe as mp # Import MediaPipe
import traceback

# --- Text-to-Speech Engine & Queue ---
tts_engine = pyttsx3.init()
tts_engine.setProperty('rate', 170) # Increased rate for faster speech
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
        except Exception as e:
            # Handle potential errors during speech, e.g., device not ready
            print(f"Error in speech worker: {e}")
            time.sleep(1) # Wait a bit before retrying

threading.Thread(target=speech_worker, daemon=True).start()

def speak_async(text):
    speech_queue.put(text)

# --- MediaPipe Face Mesh Initialization ---
mp_face_mesh = mp.solutions.face_mesh
mp_drawing = mp.solutions.drawing_utils
drawing_spec = mp_drawing.DrawingSpec(thickness=1, circle_radius=1)

# Initialize FaceMesh with more robust settings
face_mesh = mp_face_mesh.FaceMesh(
    max_num_faces=1,             # Detect up to 1 face
    min_detection_confidence=0.7, # Higher confidence for initial detection
    min_tracking_confidence=0.7  # Higher confidence for tracking
)

# --- Eye Aspect Ratio (EAR) Calculation ---
def calculate_eye_aspect_ratio(eye_landmarks):
    # Unpack the 6 eye landmarks (P1 to P6)
    # P1-P6: Vertical = P2-P6, P3-P5. Horizontal = P1-P4
    # Landmarks for left eye (indices based on MediaPipe Face Mesh)
    # horizontal_pts: 33, 133
    # vertical_pts: 159, 145, 158, 144
    
    # Check if eye_landmarks is a list of 6 points as expected
    if len(eye_landmarks) != 6:
        return 0.0 # Return 0 if not enough points

    p1, p2, p3, p4, p5, p6 = eye_landmarks

    vertical_A = distance.euclidean(p2, p6)
    vertical_B = distance.euclidean(p3, p5)
    horizontal_C = distance.euclidean(p1, p4)

    if horizontal_C == 0:
        return 0.0
    return (vertical_A + vertical_B) / (2.0 * horizontal_C)

# MediaPipe landmark indices for the eyes (example for left eye)
# These indices are standard for the face mesh model
LEFT_EYE_LANDMARKS = [362, 385, 387, 263, 373, 380] # P1, P2, P3, P4, P5, P6
RIGHT_EYE_LANDMARKS = [33, 160, 158, 133, 144, 145] # P1, P2, P3, P4, P5, P6

# --- System Configuration ---
EAR_CLOSURE_THRESHOLD = 0.23 # Adjusted for MediaPipe's accuracy
BLINK_FRAME_THRESHOLD = 3    # Number of consecutive frames eyes are closed to confirm a blink
DOUBLE_BLINK_INTERVAL = 0.7  # Max time (seconds) between two blinks for a double click
CLICK_COOLDOWN = 1.0         # Cooldown after a click (seconds)
DEBUG_MODE = True            # Set to False to hide all landmarks

# --- State Variables ---
blink_frames_closed = 0
last_blink_time = 0
last_click_time = 0
blink_history = [] # To store recent blink times for double click detection

# --- On-screen Buttons (Simplified for this example) ---
buttons = [
    {"label": "LEFT CLICK", "pos": (50, 150, 200, 220), "action": lambda: pyautogui.click()},
    {"label": "DOUBLE CLICK", "pos": (250, 150, 400, 220), "action": lambda: pyautogui.doubleClick()}
]
selected_button_idx = -1 # -1 means no button selected

SCREEN_W, SCREEN_H = pyautogui.size()

# --- Video Capture ---
camera = None
for camera_index in range(5): # Try up to 5 camera indices
    camera = cv2.VideoCapture(camera_index)
    if camera.isOpened():
        print(f"Webcam found at index {camera_index}")
        break
    camera.release() # Release if not the correct camera

if camera is None or not camera.isOpened():
    print("FATAL ERROR: Could not access the webcam.")
    print("Solutions:")
    print("1. Close other applications using the camera (Teams, Zoom, etc.)")
    print("2. Check if webcam is enabled in Device Manager")
    print("3. Restart this application")
    exit()
else:
    camera.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
    camera.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)
    camera.set(cv2.CAP_PROP_FPS, 30)

print("Blink-to-Click System Initialized. Press ESC to quit.")
speak_async("Blink to click system initialized. Please face the camera.")

while True:
    try:
        ret, frame = camera.read()
        if not ret or frame is None:
            continue

        # Flip the frame horizontally for a mirror effect
        frame = cv2.flip(frame, 1)
        rgb_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        
        h, w, _ = frame.shape
        current_time = time.time()
        
        landmarks_present = False
        
        results = face_mesh.process(rgb_frame)

        if results.multi_face_landmarks:
            landmarks_present = True
            for face_landmarks in results.multi_face_landmarks:
                # Get relevant eye landmarks from the detected face
                left_eye_coords = []
                right_eye_coords = []

                for idx in LEFT_EYE_LANDMARKS:
                    lm = face_landmarks.landmark[idx]
                    x, y = int(lm.x * w), int(lm.y * h)
                    left_eye_coords.append((x, y))

                for idx in RIGHT_EYE_LANDMARKS:
                    lm = face_landmarks.landmark[idx]
                    x, y = int(lm.x * w), int(lm.y * h)
                    right_eye_coords.append((x, y))

                # Calculate EAR for both eyes
                left_ear = calculate_eye_aspect_ratio(left_eye_coords)
                right_ear = calculate_eye_aspect_ratio(right_eye_coords)
                avg_ear = (left_ear + right_ear) / 2.0

                # --- Blink Detection Logic ---
                if avg_ear < EAR_CLOSURE_THRESHOLD:
                    blink_frames_closed += 1
                else:
                    if blink_frames_closed >= BLINK_FRAME_THRESHOLD:
                        # Confirmed blink!
                        if current_time - last_click_time > CLICK_COOLDOWN:
                            blink_history.append(current_time)
                            
                            # Clean up old blinks (only keep blinks within DOUBLE_BLINK_INTERVAL)
                            blink_history = [t for t in blink_history if current_time - t <= DOUBLE_BLINK_INTERVAL]

                            if len(blink_history) >= 2 and (blink_history[-1] - blink_history[-2] <= DOUBLE_BLINK_INTERVAL):
                                # Double Blink Detected!
                                print(">>> DOUBLE BLINK DETECTED!")
                                speak_async("Double click detected")
                                if selected_button_idx == 1: # Assuming 'DOUBLE CLICK' is at index 1
                                    buttons[selected_button_idx]["action"]()
                                last_click_time = current_time
                                blink_history = [] # Reset history after a double click
                            else:
                                # Single Blink Detected!
                                print(f">>> SINGLE BLINK DETECTED! EAR: {avg_ear:.2f}")
                                speak_async("Single click detected")
                                if selected_button_idx == 0: # Assuming 'LEFT CLICK' is at index 0
                                    buttons[selected_button_idx]["action"]()
                                last_click_time = current_time

                    blink_frames_closed = 0 # Reset frame counter

                # --- Drawing Landmarks (Optional, for Debugging) ---
                if DEBUG_MODE:
                    # Draw face mesh (optional, can be noisy)
                    # mp_drawing.draw_landmarks(
                    #     image=frame,
                    #     landmark_list=face_landmarks,
                    #     connections=mp_face_mesh.FACEMESH_TESSELATION, # Or FACEMESH_CONTOURS for outlines
                    #     landmark_drawing_spec=drawing_spec,
                    #     connection_drawing_spec=drawing_spec
                    # )
                    
                    # Draw only the eye landmarks for clarity
                    for point in left_eye_coords:
                        cv2.circle(frame, point, 2, (0, 255, 255), -1) # Yellow for left eye
                    for point in right_eye_coords:
                        cv2.circle(frame, point, 2, (0, 255, 0), -1) # Green for right eye

                    # Display EAR values
                    cv2.putText(frame, f"L-EAR: {left_ear:.2f}", (w - 150, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 255, 255), 2)
                    cv2.putText(frame, f"R-EAR: {right_ear:.2f}", (w - 150, 60), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 255, 0), 2)
                    cv2.putText(frame, f"Avg EAR: {avg_ear:.2f}", (w - 150, 90), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 2)
        else:
            # If no face detected, reset blink counter
            blink_frames_closed = 0
            blink_history = []
            if DEBUG_MODE:
                cv2.putText(frame, "No Face Detected", (w // 2 - 100, h // 2), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 0, 255), 2)


        # --- Button Selection and Drawing ---
        # For simplicity, let's assume a simple hover/gaze mechanism,
        # or you can integrate voice commands here.
        
        # Placeholder for button selection logic (e.g., based on gaze or voice)
        # For now, we'll manually set selected_button_idx for demonstration or remove
        # if you are only relying on voice commands for button selection.
        
        # Example: Gaze-based selection (requires more complex face mesh logic)
        # For demonstration, let's just highlight a button
        
        # Draw buttons on frame and handle selection (can be done via voice)
        for i, button in enumerate(buttons):
            x1, y1, x2, y2 = button["pos"]
            color = (255, 255, 255) # Default white
            
            # This is a placeholder for selection. You'd integrate your voice command logic here.
            # Example: if user says "Left Click", then set selected_button_idx = 0
            # if user says "Double Click", then set selected_button_idx = 1
            
            # For testing, let's highlight based on some simple condition
            if i == selected_button_idx: # If button is 'selected' (e.g., by voice)
                color = (0, 255, 255) # Yellow when selected
            
            cv2.rectangle(frame, (x1, y1), (x2, y2), color, 2)
            cv2.putText(frame, button["label"], (x1 + 10, y1 + 35), cv2.FONT_HERSHEY_SIMPLEX, 0.6, color, 2)


        # --- Display Instructions and Status ---
        cv2.putText(frame, "Instructions: Blink to click. Say 'left click' or 'double click'", (10, h - 20),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 255), 1)
        
        # Add a simple text for current blink state
        blink_status = "Eyes Open"
        if blink_frames_closed > 0:
            blink_status = f"Eyes Closed ({blink_frames_closed}f)"
        cv2.putText(frame, blink_status, (10, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 255, 255), 2)


        cv2.imshow("Blink-to-Click System (MediaPipe)", frame)

        key = cv2.waitKey(1) & 0xFF
        if key == 27: # ESC key to exit
            break
        elif key == ord('1'): # Simulate voice command for "Left Click"
            selected_button_idx = 0
            speak_async("Left click button selected")
        elif key == ord('2'): # Simulate voice command for "Double Click"
            selected_button_idx = 1
            speak_async("Double click button selected")
        elif key == ord('0'): # Reset selection
            selected_button_idx = -1
            speak_async("Selection reset")


    except Exception as e:
        print(f"An error occurred in the main loop: {e}")
        traceback.print_exc()
        # Optionally, break or continue after error based on desired behavior
        # break

camera.release()
cv2.destroyAllWindows()
speak_async("System terminated.")
speech_queue.put(None) # Signal the speech worker to stop
speech_queue.join()    # Wait for speech worker to finish
tts_engine.stop()
print("System Cleanly Shut Down.")