/** Browser/OS speech output. No additional LLM or audio service call. */
export function supportsSpeechOutput(): boolean {
  return typeof window !== 'undefined' && 'speechSynthesis' in window
}

export function stopSpeech(): void {
  if (supportsSpeechOutput()) window.speechSynthesis.cancel()
}

export function speakGerman(text: string): boolean {
  if (!supportsSpeechOutput() || !('SpeechSynthesisUtterance' in window)) return false
  const clean = text.replace(/\s+/g, ' ').trim().slice(0, 3500)
  if (!clean) return false
  window.speechSynthesis.cancel()
  const utterance = new SpeechSynthesisUtterance(clean)
  utterance.lang = 'de-DE'
  utterance.rate = 1.02
  utterance.pitch = 1
  // Prefer a German device voice when installed, while keeping the browser
  // fallback. Do not rely on an external TTS service.
  const german = window.speechSynthesis.getVoices().find(voice => voice.lang.toLowerCase().startsWith('de'))
  if (german) utterance.voice = german
  window.speechSynthesis.speak(utterance)
  return true
}
