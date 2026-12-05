# Blink-to-Click

Hands-free mouse control for people with limited hand mobility. A webcam tracks the user's eyes, and a deliberate **blink becomes a mouse click**. The project explores the same idea in three prototypes: a desktop Python app, a browser app with voice commands, and a Flutter UI.

## How it works

1. **Face and eye tracking:** MediaPipe Face Mesh finds eye landmarks in each webcam frame.
2. **Eye Aspect Ratio (EAR):** for each eye, `EAR = (|p2−p6| + |p3−p5|) / (2·|p1−p4|)`. The value drops sharply when the eye closes.
3. **Blink → action:** when EAR stays below a threshold (0.23 in the MediaPipe desktop app, 0.25 in the browser) for several consecutive frames (3 in the desktop app), the blink is counted and mapped to a click; on-screen buttons support single and double click.
4. **Feedback:** the desktop app announces actions with text-to-speech (`pyttsx3`).

## Prototypes

| Prototype | Files | What it does |
|---|---|---|
| Desktop (MediaPipe) | `cody.PY` | Face Mesh EAR blink detection; clicks the real mouse via `pyautogui`; spoken feedback |
| Desktop (OpenCV fallback) | `cody_fixed.PY` | Same flow using OpenCV Haar cascades instead of MediaPipe, with dwell-to-select on-screen buttons |
| Browser | `index.html`, `script.js`, `style.css`, `app.py` | MediaPipe Face Mesh in the browser plus voice commands ("single click", "double click") via the Web Speech API; `app.py` serves it with Flask |
| Mobile UI | `lib/main.dart`, `android/`, `ios/` … | Flutter UI prototype (blink counter screen) |

## Run locally

Requires Python 3.10+ and a webcam.

```bash
pip install -r requirements.txt

# Desktop app (press ESC to quit)
python cody.PY

# Browser app → open http://localhost:5000 (Chrome recommended for voice commands)
python app.py
```

Flutter prototype: `flutter pub get && flutter run`.

## Tech stack

Python · OpenCV · MediaPipe · NumPy/SciPy · PyAutoGUI · pyttsx3 · Flask · JavaScript (Web Speech API) · Flutter/Dart

## Limitations and next steps

- Thresholds are fixed; per-user calibration would reduce false clicks in different lighting
- The desktop and browser versions are separate; the Flutter app does not yet connect to the detector
- No automated tests yet
