from typing import Annotated

from fastapi import (
    APIRouter,
    Depends,
    File,
    HTTPException,
    UploadFile,
)

from app.auth import require_auth
from app.schemas import TranscriptionRead
from app.services.transcription import (
    TranscriptionError,
    transcribe_audio,
)


router = APIRouter(
    prefix="/audio",
    tags=["audio"],
    dependencies=[
        Depends(require_auth)
    ],
)


@router.post(
    "/transcribe",
    response_model=TranscriptionRead,
)
async def transcribe(
    file: Annotated[
        UploadFile,
        File(),
    ],
):
    data = await file.read()

    if not data:
        raise HTTPException(
            status_code=422,
            detail="Audio file is empty",
        )

    if len(data) > 25 * 1024 * 1024:
        raise HTTPException(
            status_code=413,
            detail="Audio file is too large",
        )

    try:
        text = transcribe_audio(
            data,
            file.filename or "voice.ogg",
            file.content_type
            or "application/octet-stream",
        )
    except TranscriptionError as exc:
        raise HTTPException(
            status_code=502,
            detail="Audio transcription unavailable",
        ) from exc

    return TranscriptionRead(
        text=text
    )
