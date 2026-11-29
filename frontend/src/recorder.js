// Records the mic and returns a base64 16 kHz mono 16-bit WAV — the format the Wispr Flow API expects.

const TARGET_RATE = 16000

export async function startRecording({ maxMs = 6000, onLevel } = {}) {
  const stream = await navigator.mediaDevices.getUserMedia({
    audio: { channelCount: 1, echoCancellation: true, noiseSuppression: true },
  })
  const ctx = new AudioContext()
  const source = ctx.createMediaStreamSource(stream)
  // ScriptProcessor is deprecated but works everywhere without an extra worklet file.
  const proc = ctx.createScriptProcessor(4096, 1, 1)
  const chunks = []
  proc.onaudioprocess = (e) => {
    const data = e.inputBuffer.getChannelData(0)
    chunks.push(new Float32Array(data))
    if (onLevel) {
      let sum = 0
      for (let i = 0; i < data.length; i++) sum += data[i] * data[i]
      onLevel(Math.min(1, Math.sqrt(sum / data.length) * 6))
    }
  }
  source.connect(proc)
  proc.connect(ctx.destination)

  let resolveStop
  const done = new Promise((r) => (resolveStop = r))
  const timer = setTimeout(() => stop(), maxMs)

  async function stop() {
    clearTimeout(timer)
    proc.disconnect()
    source.disconnect()
    stream.getTracks().forEach((t) => t.stop())
    const rate = ctx.sampleRate
    await ctx.close()
    const pcm = downsample(concat(chunks), rate, TARGET_RATE)
    resolveStop(toBase64(encodeWav(pcm, TARGET_RATE)))
  }

  return { stop, done }
}

function concat(chunks) {
  const out = new Float32Array(chunks.reduce((n, c) => n + c.length, 0))
  let o = 0
  for (const c of chunks) { out.set(c, o); o += c.length }
  return out
}

function downsample(buf, from, to) {
  if (from === to) return buf
  const ratio = from / to
  const out = new Float32Array(Math.floor(buf.length / ratio))
  for (let i = 0; i < out.length; i++) {
    // average the source samples that fall into this output sample (cheap low-pass)
    const start = Math.floor(i * ratio)
    const end = Math.min(buf.length, Math.floor((i + 1) * ratio))
    let sum = 0
    for (let j = start; j < end; j++) sum += buf[j]
    out[i] = sum / Math.max(1, end - start)
  }
  return out
}

function encodeWav(samples, rate) {
  const buf = new ArrayBuffer(44 + samples.length * 2)
  const v = new DataView(buf)
  const str = (o, s) => [...s].forEach((c, i) => v.setUint8(o + i, c.charCodeAt(0)))
  str(0, 'RIFF'); v.setUint32(4, 36 + samples.length * 2, true); str(8, 'WAVE')
  str(12, 'fmt '); v.setUint32(16, 16, true); v.setUint16(20, 1, true); v.setUint16(22, 1, true)
  v.setUint32(24, rate, true); v.setUint32(28, rate * 2, true); v.setUint16(32, 2, true); v.setUint16(34, 16, true)
  str(36, 'data'); v.setUint32(40, samples.length * 2, true)
  for (let i = 0; i < samples.length; i++) {
    const s = Math.max(-1, Math.min(1, samples[i]))
    v.setInt16(44 + i * 2, s < 0 ? s * 0x8000 : s * 0x7fff, true)
  }
  return buf
}

function toBase64(buf) {
  const bytes = new Uint8Array(buf)
  let bin = ''
  for (let i = 0; i < bytes.length; i += 0x8000) bin += String.fromCharCode(...bytes.subarray(i, i + 0x8000))
  return btoa(bin)
}
