# IRONCLAD Voice Authentication Service

Voice-based authentication for high-stakes infrastructure operations. Part of the IRONCLAD AI-native infrastructure platform.

## Overview

This service provides:
- **Speaker Enrollment**: Create unique voiceprints from audio samples
- **Speaker Verification**: Verify identity against enrolled voiceprint
- **Session Tokens**: JWT tokens valid for 15 minutes after successful verification

## Quick Start

### Prerequisites

- Python 3.9+
- ~2GB disk space for models

### Installation

```bash
cd azure-project/voice-auth

# Create virtual environment
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt

# Copy environment template
cp .env.example .env
# Edit .env with your settings
```

### Running the Service

```bash
# Development mode (with auto-reload)
python -m app.main

# Or using uvicorn directly
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

The API will be available at `http://localhost:8000`
- Swagger docs: `http://localhost:8000/docs`
- Health check: `http://localhost:8000/health`

## API Endpoints

### Enrollment

```bash
# Enroll a user with their voice
curl -X POST "http://localhost:8000/api/voice/enroll" \
  -F "audio=@sample.wav" \
  -F "user_id=user123" \
  -F "display_name=John Doe"
```

**Requirements:**
- Audio: 10-60 seconds of speech
- Format: WAV (preferred), MP3, or other audio formats

### Verification

```bash
# Verify a user's voice
curl -X POST "http://localhost:8000/api/voice/verify" \
  -F "audio=@verify.wav" \
  -F "user_id=user123"
```

**Response:**
```json
{
  "success": true,
  "data": {
    "verified": true,
    "similarity": 0.89,
    "threshold": 0.65,
    "user_id": "user123",
    "session_token": "eyJ...",
    "session_expires_at": "2026-01-02T15:30:00"
  },
  "timestamp": "2026-01-02T15:15:00"
}
```

### Session Token Validation

```bash
# Verify a session token is still valid
curl -X POST "http://localhost:8000/api/voice/verify-token" \
  -F "token=eyJ..."
```

## Architecture

```
voice-auth/
├── app/
│   ├── main.py              # FastAPI entry point
│   ├── config.py            # Environment configuration
│   ├── routes/
│   │   ├── health.py        # Health checks
│   │   ├── enroll.py        # Enrollment endpoints
│   │   └── verify.py        # Verification endpoints
│   ├── services/
│   │   ├── speaker_service.py   # Resemblyzer integration
│   │   └── storage_service.py   # SQLite + embeddings
│   └── models/
│       ├── enrollment.py    # Pydantic models
│       └── verification.py
├── data/
│   └── voiceprints/         # SQLite DB + .npy embeddings
├── requirements.txt
└── .env.example
```

## Configuration

Key environment variables:

| Variable | Default | Description |
|----------|---------|-------------|
| `SECRET_KEY` | (required) | JWT signing key |
| `SESSION_TTL_MINUTES` | 15 | Voice auth session duration |
| `SIMILARITY_THRESHOLD` | 0.65 | Verification threshold (0-1) |
| `MIN_AUDIO_DURATION_SECONDS` | 10 | Minimum enrollment audio |
| `MAX_AUDIO_DURATION_SECONDS` | 60 | Maximum enrollment audio |

## Integration with IRONCLAD

This service is designed to be a trust gate for dangerous infrastructure operations:

1. **Frontend** detects a dangerous operation (destroy, IAM modify, etc.)
2. **Frontend** calls `/api/voice/verify` with user's voice
3. **Service** returns session token if verified
4. **Frontend** includes token in subsequent requests
5. **Backend middleware** validates token before allowing operation

## Phases

- **Phase 1 (Current)**: Speaker verification with Resemblyzer
- **Phase 2**: Anti-spoofing with RawNet2
- **Phase 3**: Speech-to-text with NeMo ASR for challenge-response
- **Phase 4**: Integration middleware for dangerous operation gating

## Security Considerations

- Voiceprints are stored as 256-dimensional embeddings, not raw audio
- Session tokens expire after 15 minutes
- Re-enrollment requires deleting existing enrollment first
- Production should use HTTPS and proper secret management

## Testing

```bash
# Run tests
pytest tests/

# With coverage
pytest tests/ --cov=app
```

## License

Internal IRONCLAD project.
