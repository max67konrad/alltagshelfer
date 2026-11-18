import { audioExtension, audioUploadError, VOICE_MAX_BYTES } from './voiceFormats'

/** The microphone audio is uploaded exactly once after a deliberate stop.
 * No prompt or API key is sent from the browser. The existing logged-in
 * same-origin session is used. No browser cache or local persistence.
 */
export async function transcribeAudio(file: Blob, signal?: AbortSignal): Promise<string> {
  if (!file.size) throw new Error('Die Aufnahme ist leer. Bitte sprich etwas länger.')
  if (file.size > VOICE_MAX_BYTES) throw new Error('Die Audiodatei ist zu groß (maximal 20 MB).')
  const form = new FormData()
  form.append('file', file, 'alltagshelfer-sprache.' + audioExtension(file.type))
  let response: Response
  try {
    response = await fetch('/api/audio/transcribe', {
      method: 'POST', credentials: 'same-origin', body: form, signal,
      cache: 'no-store',
    })
  } catch (error) {
    if (signal?.aborted) throw new DOMException('Abgebrochen', 'AbortError')
    throw new Error('Keine Verbindung zur Spracherkennung. Prüfe deine VPN-Verbindung.')
  }
  if (!response.ok) throw new Error(audioUploadError(response.status))
  const payload: unknown = await response.json()
  if (!payload || typeof payload !== 'object' || !('text' in payload) ||
      typeof payload.text !== 'string' || !payload.text.trim()) {
    throw new Error('Es wurde keine Sprache erkannt. Bitte versuche es erneut.')
  }
  return payload.text.trim().slice(0, 5000)
}
