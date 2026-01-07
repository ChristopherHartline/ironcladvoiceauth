# IRONCLAD Voice Authentication - How-To Guide

A step-by-step guide to setting up and using the voice authentication service.

---

## Table of Contents

1. [Prerequisites](#prerequisites)
2. [Installation](#installation)
3. [Configuration](#configuration)
4. [Starting the Service](#starting-the-service)
5. [Enrolling a Voice](#enrolling-a-voice)
6. [Verifying a Voice](#verifying-a-voice)
7. [Using Session Tokens](#using-session-tokens)
8. [Testing with Sample Audio](#testing-with-sample-audio)
9. [Troubleshooting](#troubleshooting)
10. [Integration Examples](#integration-examples)

---

## Prerequisites

### System Requirements

- **Python**: 3.9 or higher
- **Disk Space**: ~2GB (for ML models)
- **RAM**: 4GB minimum (8GB recommended)
- **OS**: macOS, Linux, or Windows

### Check Python Version

```bash
python --version
# Should show Python 3.9.x or higher
```

---

## Installation

### Step 1: Navigate to the voice-auth directory

```bash
cd /Users/christopherhartline/Desktop/Development/ironclad/azure-project/voice-auth
```

### Step 2: Create a virtual environment

```bash
# Create the virtual environment
python -m venv venv

# Activate it
# On macOS/Linux:
source venv/bin/activate

# On Windows:
# venv\Scripts\activate
```

You should see `(venv)` at the beginning of your terminal prompt.

### Step 3: Install dependencies

```bash
pip install --upgrade pip
pip install -r requirements.txt
```

This will install:
- FastAPI (web framework)
- Resemblyzer (speaker verification)
- librosa/soundfile (audio processing)
- And other dependencies

**Note**: First-time installation may take 5-10 minutes as it downloads ML models.

### Step 4: Create your environment file

```bash
cp .env.example .env
```

---

## Configuration

Edit the `.env` file with your settings:

```bash
# Open in your preferred editor
nano .env
# or
code .env
```

### Required Settings

```ini
# IMPORTANT: Change this to a secure random string in production
SECRET_KEY=your-secure-random-key-at-least-32-chars

# Application mode
APP_ENV=development
DEBUG=true
```

### Optional Settings

```ini
# Adjust verification sensitivity (0.0 to 1.0)
# Higher = stricter matching, fewer false positives
# Lower = more lenient, fewer false negatives
SIMILARITY_THRESHOLD=0.65

# Session duration after successful verification
SESSION_TTL_MINUTES=15

# Audio requirements
MIN_AUDIO_DURATION_SECONDS=10
MAX_AUDIO_DURATION_SECONDS=60
```

### Generate a Secure Secret Key

```bash
# Generate a random secret key
python -c "import secrets; print(secrets.token_urlsafe(32))"
```

Copy the output and paste it as your `SECRET_KEY` value.

---

## Starting the Service

### Development Mode (with auto-reload)

```bash
# Make sure you're in the voice-auth directory with venv activated
python -m app.main
```

Or using uvicorn directly:

```bash
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

### What You Should See

```
2026-01-03 10:00:00 - app.main - INFO - Starting IRONCLAD Voice Auth v0.1.0
2026-01-03 10:00:00 - app.main - INFO - Environment: development
2026-01-03 10:00:00 - app.main - INFO - Debug mode: True
2026-01-03 10:00:00 - app.services.storage_service - INFO - Database initialized
INFO:     Uvicorn running on http://0.0.0.0:8000 (Press CTRL+C to quit)
```

### Verify It's Running

Open your browser to: http://localhost:8000

You should see:
```json
{
  "service": "IRONCLAD Voice Authentication",
  "version": "0.1.0",
  "docs": "/docs",
  "health": "/health"
}
```

### Interactive API Documentation

Visit http://localhost:8000/docs for the Swagger UI where you can test all endpoints interactively.

---

## Enrolling a Voice

Enrollment creates a unique voiceprint from an audio sample. You need 10-60 seconds of clear speech.

### Recording Tips

1. **Environment**: Record in a quiet room
2. **Duration**: 15-30 seconds is ideal
3. **Content**: Natural speech (reading, counting, describing something)
4. **Format**: WAV preferred (MP3, M4A also work)

### Option A: Using curl

```bash
curl -X POST "http://localhost:8000/api/voice/enroll" \
  -F "audio=@/path/to/your/recording.wav" \
  -F "user_id=john.doe" \
  -F "display_name=John Doe"
```

### Option B: Using the Swagger UI

1. Go to http://localhost:8000/docs
2. Find `POST /api/voice/enroll`
3. Click "Try it out"
4. Upload your audio file
5. Enter `user_id` (e.g., "john.doe")
6. Optionally enter `display_name`
7. Click "Execute"

### Option C: Using Python

```python
import requests

url = "http://localhost:8000/api/voice/enroll"
files = {"audio": open("recording.wav", "rb")}
data = {"user_id": "john.doe", "display_name": "John Doe"}

response = requests.post(url, files=files, data=data)
print(response.json())
```

### Successful Response

```json
{
  "success": true,
  "data": {
    "enrollment_id": "a1b2c3d4-e5f6-7890-abcd-ef1234567890",
    "user_id": "john.doe",
    "display_name": "John Doe",
    "created_at": "2026-01-03T10:15:00.000000",
    "audio_duration_seconds": 22.5
  },
  "timestamp": "2026-01-03T10:15:00.000000"
}
```

### Check Enrollment Status

```bash
curl "http://localhost:8000/api/voice/enrollments/john.doe"
```

---

## Verifying a Voice

Verification compares new audio against the stored voiceprint.

### Recording Tips for Verification

1. **Duration**: 5+ seconds (shorter than enrollment is OK)
2. **Same person**: Must be the enrolled user
3. **Similar conditions**: Similar microphone/environment helps

### Option A: Using curl

```bash
curl -X POST "http://localhost:8000/api/voice/verify" \
  -F "audio=@/path/to/verification.wav" \
  -F "user_id=john.doe"
```

### Option B: Using Python

```python
import requests

url = "http://localhost:8000/api/voice/verify"
files = {"audio": open("verification.wav", "rb")}
data = {"user_id": "john.doe"}

response = requests.post(url, files=files, data=data)
result = response.json()

if result["data"]["verified"]:
    print(f"✓ Verified! Similarity: {result['data']['similarity']:.2%}")
    print(f"  Session token: {result['data']['session_token'][:20]}...")
else:
    print(f"✗ Not verified. Similarity: {result['data']['similarity']:.2%}")
    print(f"  Threshold: {result['data']['threshold']:.2%}")
```

### Successful Verification Response

```json
{
  "success": true,
  "data": {
    "verified": true,
    "similarity": 0.89,
    "threshold": 0.65,
    "user_id": "john.doe",
    "session_token": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...",
    "session_expires_at": "2026-01-03T10:45:00.000000"
  },
  "timestamp": "2026-01-03T10:30:00.000000"
}
```

### Failed Verification Response

```json
{
  "success": true,
  "data": {
    "verified": false,
    "similarity": 0.42,
    "threshold": 0.65,
    "user_id": "john.doe",
    "session_token": null,
    "session_expires_at": null
  },
  "timestamp": "2026-01-03T10:30:00.000000"
}
```

---

## Using Session Tokens

After successful verification, you receive a JWT token valid for 15 minutes.

### Validate a Token

```bash
curl -X POST "http://localhost:8000/api/voice/verify-token" \
  -F "token=eyJhbGciOiJIUzI1NiIs..."
```

### Use Token in Your Application

```python
# After verification
session_token = result["data"]["session_token"]

# Include in subsequent API calls
headers = {
    "Authorization": f"Bearer {session_token}"
}

# Your protected API call
response = requests.post(
    "http://your-api/dangerous-operation",
    headers=headers,
    json={"action": "terraform_destroy", "target": "dev-environment"}
)
```

### Token Expiration

Tokens expire after 15 minutes (configurable via `SESSION_TTL_MINUTES`).

When expired, you'll need to re-verify with voice.

---

## Testing with Sample Audio

### Record Test Audio on macOS

```bash
# Record 15 seconds of audio (speak during recording)
# Press Ctrl+C to stop early
rec -r 16000 -c 1 enrollment.wav trim 0 15

# Or use QuickTime Player:
# 1. Open QuickTime Player
# 2. File > New Audio Recording
# 3. Record 15-30 seconds of speech
# 4. Save as enrollment.wav
```

### Record Test Audio on Linux

```bash
# Using arecord
arecord -f cd -t wav -d 15 enrollment.wav

# Or using sox
rec enrollment.wav trim 0 15
```

### Record Test Audio on Windows

```powershell
# Use Voice Recorder app
# 1. Open Voice Recorder
# 2. Record 15-30 seconds
# 3. Save/export as WAV
```

### Generate Test Audio with Text-to-Speech (for testing only)

```bash
# macOS - generate test audio
say -o test.aiff "Hello, this is a test of the voice authentication system. \
I am speaking clearly and naturally to create a voiceprint for testing purposes."
# Convert to WAV
ffmpeg -i test.aiff -ar 16000 -ac 1 test.wav
```

**Note**: TTS audio will work for basic testing but won't create a real human voiceprint.

---

## Troubleshooting

### Problem: "Audio too short"

**Solution**: Record at least 10 seconds for enrollment, 5 seconds for verification.

```bash
# Check audio duration
ffprobe -v error -show_entries format=duration -of default=noprint_wrappers=1:nokey=1 your_audio.wav
```

### Problem: "Invalid audio file"

**Solution**: Ensure the file is a valid audio format.

```bash
# Convert to compatible WAV format
ffmpeg -i input.mp3 -ar 16000 -ac 1 output.wav
```

### Problem: Low similarity scores

**Possible causes**:
1. Different microphone between enrollment and verification
2. Background noise
3. Different speaking volume/tone
4. Audio too short

**Solutions**:
- Re-enroll with longer, clearer audio (20-30 seconds)
- Use same microphone for both enrollment and verification
- Record in quieter environment
- Lower the `SIMILARITY_THRESHOLD` in `.env` (e.g., 0.55)

### Problem: "User not enrolled"

**Solution**: Enroll the user first before verification.

```bash
# Check if user is enrolled
curl "http://localhost:8000/api/voice/enrollments/your_user_id"
```

### Problem: Service won't start

**Check**:
1. Virtual environment is activated: `which python` should show venv path
2. All dependencies installed: `pip list | grep fastapi`
3. Port 8000 not in use: `lsof -i :8000`

### Problem: First request is slow

**Explanation**: The Resemblyzer model loads lazily on first use (~5-10 seconds).

**Solution**: This is normal. Subsequent requests will be fast (~100ms).

---

## Integration Examples

### JavaScript/Browser Integration

```javascript
// Voice enrollment from browser
async function enrollVoice(audioBlob, userId) {
  const formData = new FormData();
  formData.append('audio', audioBlob, 'recording.wav');
  formData.append('user_id', userId);

  const response = await fetch('http://localhost:8000/api/voice/enroll', {
    method: 'POST',
    body: formData
  });

  return response.json();
}

// Voice verification from browser
async function verifyVoice(audioBlob, userId) {
  const formData = new FormData();
  formData.append('audio', audioBlob, 'recording.wav');
  formData.append('user_id', userId);

  const response = await fetch('http://localhost:8000/api/voice/verify', {
    method: 'POST',
    body: formData
  });

  const result = await response.json();

  if (result.data.verified) {
    // Store session token
    sessionStorage.setItem('voiceAuthToken', result.data.session_token);
    return true;
  }
  return false;
}

// Recording audio in browser
async function recordAudio(durationMs = 15000) {
  const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
  const mediaRecorder = new MediaRecorder(stream);
  const chunks = [];

  mediaRecorder.ondataavailable = (e) => chunks.push(e.data);

  return new Promise((resolve) => {
    mediaRecorder.onstop = () => {
      const blob = new Blob(chunks, { type: 'audio/wav' });
      stream.getTracks().forEach(track => track.stop());
      resolve(blob);
    };

    mediaRecorder.start();
    setTimeout(() => mediaRecorder.stop(), durationMs);
  });
}

// Usage example
async function handleEnrollment() {
  console.log('Recording for 15 seconds...');
  const audioBlob = await recordAudio(15000);

  console.log('Enrolling voice...');
  const result = await enrollVoice(audioBlob, 'user123');

  if (result.success) {
    console.log('Enrollment successful!', result.data.enrollment_id);
  } else {
    console.error('Enrollment failed:', result.error);
  }
}
```

### Python Integration for Dangerous Operations

```python
import requests

class VoiceAuthClient:
    def __init__(self, base_url="http://localhost:8000"):
        self.base_url = base_url
        self.session_token = None

    def enroll(self, audio_path: str, user_id: str) -> dict:
        """Enroll a user's voice."""
        with open(audio_path, 'rb') as f:
            response = requests.post(
                f"{self.base_url}/api/voice/enroll",
                files={"audio": f},
                data={"user_id": user_id}
            )
        return response.json()

    def verify(self, audio_path: str, user_id: str) -> bool:
        """Verify user's voice and store session token."""
        with open(audio_path, 'rb') as f:
            response = requests.post(
                f"{self.base_url}/api/voice/verify",
                files={"audio": f},
                data={"user_id": user_id}
            )

        result = response.json()
        if result["data"]["verified"]:
            self.session_token = result["data"]["session_token"]
            return True
        return False

    def is_authenticated(self) -> bool:
        """Check if current session is valid."""
        if not self.session_token:
            return False

        response = requests.post(
            f"{self.base_url}/api/voice/verify-token",
            data={"token": self.session_token}
        )
        return response.json().get("data", {}).get("valid", False)


# Usage with dangerous operations
def terraform_destroy(target: str, voice_client: VoiceAuthClient):
    """Execute terraform destroy with voice verification."""

    if not voice_client.is_authenticated():
        print("Voice verification required for destructive operations.")
        print("Please record your voice for verification...")

        # In a real app, you'd record audio here
        audio_path = input("Enter path to verification audio: ")
        user_id = input("Enter your user ID: ")

        if not voice_client.verify(audio_path, user_id):
            raise PermissionError("Voice verification failed!")

        print("Voice verified successfully!")

    # Proceed with dangerous operation
    print(f"Executing: terraform destroy {target}")
    # ... actual terraform command here ...
```

---

## Quick Reference

### Endpoints

| Method | Endpoint | Purpose |
|--------|----------|---------|
| GET | `/health` | Health check |
| POST | `/api/voice/enroll` | Enroll voiceprint |
| POST | `/api/voice/verify` | Verify speaker |
| POST | `/api/voice/verify-token` | Validate session |
| GET | `/api/voice/enrollments/{user_id}` | Check enrollment |
| DELETE | `/api/voice/enrollments/{user_id}` | Remove enrollment |

### Audio Requirements

| Operation | Min Duration | Max Duration | Format |
|-----------|--------------|--------------|--------|
| Enrollment | 10 seconds | 60 seconds | WAV, MP3, M4A |
| Verification | 5 seconds | 60 seconds | WAV, MP3, M4A |

### Response Format

All responses follow this structure:

```json
{
  "success": true,
  "data": { ... },
  "timestamp": "2026-01-03T10:00:00.000000"
}
```

Or on error:

```json
{
  "success": false,
  "error": "Description of what went wrong",
  "error_code": "ERROR_CODE",
  "timestamp": "2026-01-03T10:00:00.000000"
}
```

---

## Next Steps

Once you're comfortable with the basics:

1. **Phase 2**: We'll add anti-spoofing to reject synthetic/deepfake audio
2. **Phase 3**: We'll add speech-to-text for challenge-response verification
3. **Phase 4**: We'll add middleware to gate dangerous infrastructure operations

Questions? Issues? Check the main [README.md](README.md) or open an issue.
