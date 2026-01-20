# Backend: FastAPI service

This directory contains the Python backend for the AI music generator.  It exposes a REST API for generating audio and retrieving files.  The API enforces a per‑user generation quota (default: one song) and stores metadata in a SQLite database.

## Endpoints

| Method | Path           | Description                                      |
|-------:|---------------:|--------------------------------------------------|
| `GET`  | `/`           | Health check. Returns a simple JSON message.    |
| `POST` | `/generate`   | Generate a new track (enforcing quota).        |
| `GET`  | `/tracks/{id}` | Stream/download a previously generated track.   |

### `POST /generate`

Request body (JSON):

```json
{
  "user_id": "string",     // required unique identifier for the caller
  "prompt": "string",     // required prompt describing the desired song
  "duration": 10.0,        // optional length in seconds (0 < duration ≤ 120)
  "bpm": 120              // optional tempo (unused by dummy generator)
}
```

Response on success (`200 OK`):

```json
{
  "track_id": "9f0b2f...",
  "file_path": "/absolute/path/to/file.wav",
  "provenance": {
    "prompt": "User's original prompt",
    "generated_at": "2025-08-30T05:30:00.000000",
    "user_id": "abc123"
  }
}
```

Response on quota exceeded (`403 Forbidden`):

```json
{
  "detail": "User abc123 has reached the generation quota"
}
```

### `GET /tracks/{id}`

Returns the generated WAV file.  If the track does not exist a `404` error is returned.

## Configuration

Settings are defined in `app/config.py` and can be overridden with environment variables:

| Variable              | Default             | Description                               |
|----------------------:|--------------------:|-------------------------------------------|
| `APP_PORT`           | `8000`             | Port on which the API listens             |
| `OUTPUT_DIR`         | `backend/outputs`  | Directory to write generated WAV files    |
| `DB_PATH`            | `backend/database.db` | Location of the SQLite database          |
| `MAX_TRACKS_PER_USER` | `1`                | Maximum number of tracks per user         |
| `SAMPLE_RATE`        | `44100`            | Sample rate used for dummy generation     |

## Extending the generator

The `app/utils.py` module contains a simple `generate_sine_wave` function that writes a sine wave to disk.  Replace this with an actual AI music model by importing and calling your provider of choice, then writing the output to a `.wav` file.  The rest of the system will continue to function as long as the function returns `(track_id: str, file_path: Path)`.

## Development

Run the API with reloading:

```bash
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

Run tests with pytest (tests are not included in this MVP but you can add your own):

```bash
pytest
```