from pathlib import Path
from typing import Annotated

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from starlette.concurrency import run_in_threadpool

from app.auth import require_auth
from app.schemas import TranscriptionRead
from app.services.transcription import TranscriptionError, transcribe_audio

# Groq's free-tier upload limit. Read at most MAX + 1 bytes into memory.
MAX_AUDIO_BYTES = 25 * 1024 * 1024
SUPPORTED_SUFFIXES = {
    ".m4a", ".mp4", ".mp3", ".wav", ".ogg", ".webm",
    ".flac", ".mpeg", ".mpga",
}

router = APIRouter(
    prefix="/audio",
    tags=["audio"],
    dependencies=[Depends(require_auth)],
)


@router.post("/transcribe", response_model=TranscriptionRead)
async def transcribe(file: Annotated[UploadFile, File()]):
    filename = Path(file.filename or "voice.m4a").name
    if Path(filename).suffix.lower() not in SUPPORTED_SUFFIXES:
        raise HTTPException(status_code=415, detail="Audioformat nicht unterstützt")

    # A browser can upload a large body despite the client-side size check.
    # Bounded read prevents loading an arbitrary upload into application RAM.
    try:
        data = await file.read(MAX_AUDIO_BYTES + 1)
    finally:
        await file.close()

    if not data:
        raise HTTPException(status_code=422, detail="Die Audioaufnahme ist leer")
    if len(data) > MAX_AUDIO_BYTES:
        raise HTTPException(status_code=413, detail="Audiodatei ist zu groß")

    try:
        # Existing Groq SDK call is synchronous; offload it so it cannot
        # block the FastAPI event loop for the rest of the app.
        text = await run_in_threadpool(
            transcribe_audio,
            data,
            filename,
            file.content_type or "application/octet-stream",
        )
    except TranscriptionError as exc:
        raise HTTPException(
            status_code=429 if exc.rate_limited else 502,
            detail="Kostenloses Sprachkontingent erreicht" if exc.rate_limited
            else "Spracherkennung derzeit nicht verfügbar"
        ) from exc

    return TranscriptionRead(text=text[:5000])
