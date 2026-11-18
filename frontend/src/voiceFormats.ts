/** Safari typically produces audio/mp4, Chromium produces audio/webm.
 * Never trust the extension to bypass the backend upload limits.
 */
export const VOICE_MAX_BYTES = 20 * 1024 * 1024
export const VOICE_MAX_SECONDS = 90

export const RECORDER_FORMATS = [
  { mime: 'audio/mp4', extension: 'm4a' },
  { mime: 'audio/webm;codecs=opus', extension: 'webm' },
  { mime: 'audio/webm', extension: 'webm' },
  { mime: 'audio/ogg;codecs=opus', extension: 'ogg' },
  { mime: 'audio/ogg', extension: 'ogg' },
] as const

export function preferredRecorderMime(isSupported: (mime: string) => boolean): string | undefined {
  return RECORDER_FORMATS.find(item => isSupported(item.mime))?.mime
}

export function audioExtension(mime: string): string {
  const value = mime.toLowerCase()
  if (value.startsWith('audio/mp4') || value.startsWith('audio/x-m4a')) return 'm4a'
  if (value.startsWith('audio/webm')) return 'webm'
  if (value.startsWith('audio/ogg')) return 'ogg'
  if (value.startsWith('audio/wav') || value.startsWith('audio/x-wav')) return 'wav'
  if (value.startsWith('audio/mpeg') || value.startsWith('audio/mp3')) return 'mp3'
  return 'm4a'
}

export function audioUploadError(status: number): string {
  if (status === 413) return 'Die Audiodatei ist zu groß (maximal 20 MB).'
  if (status === 415) return 'Dieses Audioformat wird nicht unterstützt. Bitte M4A, MP3, WAV, OGG oder WebM verwenden.'
  if (status === 429) return 'Das kostenlose Sprachlimit wurde erreicht. Versuch es später erneut.'
  if (status === 401 || status === 403) return 'Bitte melde dich erneut an und starte dann die Spracheingabe.'
  if (status === 502 || status === 503) return 'Spracherkennung ist gerade nicht erreichbar. Der Text kann weiterhin getippt werden.'
  return 'Die Spracherkennung ist fehlgeschlagen. Bitte versuche es erneut.'
}


export function voiceUploadFilename(audio: Blob): string {
  if (typeof File !== 'undefined' && audio instanceof File) {
    const extension = audio.name.toLowerCase().match(/\.([a-z0-9]+)$/)?.[1]
    if (extension && ['m4a', 'mp4', 'mp3', 'wav', 'ogg', 'webm', 'flac', 'mpeg', 'mpga'].includes(extension)) {
      return 'alltagshelfer-sprache.' + extension
    }
  }
  return 'alltagshelfer-sprache.' + audioExtension(audio.type)
}
