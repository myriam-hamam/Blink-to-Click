// Global variables
const videoElement = document.getElementById('webcam');
const canvasElement = document.getElementById('overlay');
const canvasCtx = canvasElement.getContext('2d');
const loadingElement = document.getElementById('loading');
const blinkStatus = document.getElementById('blink-status');
const voiceStatus = document.getElementById('voice-status');

let blinkState = false;
let lastBlinkTime = 0;
let blinkHistory = []; // Store recent blink timestamps
const BLINK_EAR_THRESHOLD = 0.25; // Matches system code
const BLINK_COOLDOWN_MS = 500; // Min gap between blinks (inspired by system code)
const DOUBLE_BLINK_MAX_GAP_MS = 800; // Max gap for double blink
let lastClickTime = 0;
const CLICK_COOLDOWN = 500; // Prevent rapid clicks

// Text-to-speech function (async, inspired by system code)
function speak(text) {
    if ('speechSynthesis' in window) {
        const utter = new SpeechSynthesisUtterance(text);
        utter.rate = 1.2; // Slightly faster for responsiveness
        window.speechSynthesis.speak(utter);
    }
}

// Trigger click actions (simulates pyautogui clicks via DOM events)
function triggerClick(type = "single") {
    const now = Date.now();
    if (now - lastClickTime < CLICK_COOLDOWN) return; // Cooldown
    lastClickTime = now;

    let btn, actionText;
    if (type === "single") {
        btn = document.getElementById('btnClick');
        actionText = "Single click triggered";
        console.log(">>> LEFT CLICK (simulated pyautogui.click())");
    } else if (type === "double") {
        btn = document.getElementById('btnDoubleClick');
        actionText = "Double click triggered";
        console.log(">>> DOUBLE CLICK (simulated pyautogui.doubleClick())");
    }

    // Visual feedback
    btn.style.backgroundColor = '#34A853';
    setTimeout(() => btn.style.backgroundColor = '', 300);

    // Speak and update status
    speak(actionText);
    blinkStatus.textContent = `Status: ${actionText}`;
    setTimeout(() => blinkStatus.textContent = 'Status: Waiting for blink...', 2000);
}

// Initialize FaceMesh
const faceMesh = new FaceMesh({
    locateFile: (file) => `https://cdn.jsdelivr.net/npm/@mediapipe/face_mesh/${file}`
});
faceMesh.setOptions({
    maxNumFaces: 1,
    refineLandmarks: true,
    minDetectionConfidence: 0.5,
    minTrackingConfidence: 0.5
});

// FaceMesh results handler (improved EAR calculation and double-blink logic)
faceMesh.onResults(results => {
    canvasCtx.save();
    canvasCtx.clearRect(0, 0, canvasElement.width, canvasElement.height);
    canvasCtx.drawImage(results.image, 0, 0, canvasElement.width, canvasElement.height);

    if (results.multiFaceLandmarks && results.multiFaceLandmarks.length > 0) {
        const landmarks = results.multiFaceLandmarks[0];

        // Draw face mesh (optional, for visualization)
        drawConnectors(canvasCtx, landmarks, FACEMESH_TESSELATION, { color: '#00FF00', lineWidth: 1 });
        drawLandmarks(canvasCtx, landmarks, { color: '#FF0000', lineWidth: 1 });

        // EAR calculation for left eye (matches system code indices)
        const leftEyeIndices = [33, 160, 158, 133, 153, 144];
        const eyePoints = leftEyeIndices.map(i => landmarks[i]);
        function distance(a, b) { return Math.hypot(a.x - b.x, a.y - b.y); }
        const vertical1 = distance(eyePoints[1], eyePoints[5]);
        const vertical2 = distance(eyePoints[2], eyePoints[4]);
        const horizontal = distance(eyePoints[0], eyePoints[3]);
        const EAR = (vertical1 + vertical2) / (2.0 * horizontal);

        const now = Date.now();

        if (EAR < BLINK_EAR_THRESHOLD) {
            blinkState = true; // Eyes closed
        } else {
            if (blinkState && now - lastBlinkTime > BLINK_COOLDOWN_MS) {
                lastBlinkTime = now;
                blinkState = false;

                // Add to blink history for double-blink detection
                blinkHistory.push(now);
                blinkHistory = blinkHistory.filter(t => now - t < DOUBLE_BLINK_MAX_GAP_MS);

                if (blinkHistory.length === 2) {
                    triggerClick("double"); // Double blink
                    blinkHistory = [];
                } else {
                    setTimeout(() => {
                        if (blinkHistory.length === 1) triggerClick("single"); // Single blink
                        blinkHistory = [];
                    }, DOUBLE_BLINK_MAX_GAP_MS);
                }
            }
        }
    }

    canvasCtx.restore();
});

// Initialize camera
const camera = new Camera(videoElement, {
    onFrame: async () => { await faceMesh.send({ image: videoElement }); },
    width: 640,
    height: 480
});

// Start camera with error handling
async function startCamera() {
    try {
        await camera.start();
        loadingElement.style.display = 'none';
        speak("Camera initialized. Blink to click!");
    } catch (error) {
        loadingElement.textContent = 'Error: Camera access denied. Please allow camera permissions and refresh.';
        console.error('Camera error:', error);
    }
}

// Check for camera support
if (navigator.mediaDevices && navigator.mediaDevices.getUserMedia) {
    startCamera();
} else {
    loadingElement.textContent = 'Error: Camera not supported in this browser.';
}

// Voice command setup (improved error handling)
const SpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition;
if (SpeechRecognition) {
    const recognition = new SpeechRecognition();
    recognition.continuous = true;
    recognition.lang = 'en-US';
    recognition.interimResults = false;

    recognition.onresult = (event) => {
        for (let i = event.resultIndex; i < event.results.length; i++) {
            if (event.results[i].isFinal) {
                const command = event.results[i][0].transcript.trim().toLowerCase();
                console.log("Voice Command Detected:", command);
                voiceStatus.textContent = `Voice: "${command}"`;

                if (command.includes("single click") || command === "click") {
                    triggerClick("single");
                } else if (command.includes("double click")) {
                    triggerClick("double");
                }
                setTimeout(() => voiceStatus.textContent = 'Voice: Listening...', 2000);
            }
        }
    };

    recognition.onerror = (e) => {
        console.error("Voice Recognition Error:", e);
        voiceStatus.textContent = 'Voice: Error - Check microphone permissions.';
    };

    recognition.onend = () => {
        recognition.start(); // Restart automatically
    };

    recognition.start();
} else {
    voiceStatus.textContent = 'Voice: Not supported in this browser.';
}

// Button event listeners (for manual testing)
document.getElementById('btnClick').addEventListener('click', () => triggerClick("single"));
document.getElementById('btnDoubleClick').addEventListener('click', () => triggerClick("double"));