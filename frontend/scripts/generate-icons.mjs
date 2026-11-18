/** Render the Alltagshelfer AH app artwork for iOS and PWA at build time.
 * Source: a compact, Brotli-compressed 192x192 RGB master in ah-icon-source.b64.
 * This keeps the checked-in artwork reproducible with Node's built-in modules
 * and prevents older decorative icons from overwriting the iPhone icon.
 */
import { readFileSync, mkdirSync, writeFileSync } from 'node:fs'
import { join } from 'node:path'
import { brotliDecompressSync, deflateSync } from 'node:zlib'
import { fileURLToPath } from 'node:url'

const dir = fileURLToPath(new URL('../public/icons/', import.meta.url))
const compressed = readFileSync(new URL('./ah-icon-source.b64', import.meta.url), 'utf8').trim()
const master = brotliDecompressSync(Buffer.from(compressed, 'base64'))
const sourceSize = 192
if (master.length !== sourceSize * sourceSize * 3) {
  throw new Error('Alltagshelfer AH icon source is not a 192x192 RGB image')
}
mkdirSync(dir, { recursive: true })

const crcTable = new Uint32Array(256)
for (let n = 0; n < 256; n++) {
  let c = n
  for (let k = 0; k < 8; k++) c = c & 1 ? (0xedb88320 ^ (c >>> 1)) : (c >>> 1)
  crcTable[n] = c >>> 0
}
function crc32(bytes) {
  let crc = 0xffffffff
  for (const byte of bytes) crc = crcTable[(crc ^ byte) & 255] ^ (crc >>> 8)
  return (crc ^ 0xffffffff) >>> 0
}
function chunk(type, data) {
  const kind = Buffer.from(type)
  const len = Buffer.alloc(4)
  len.writeUInt32BE(data.length)
  const sum = Buffer.alloc(4)
  sum.writeUInt32BE(crc32(Buffer.concat([kind, data])))
  return Buffer.concat([len, kind, data, sum])
}

function sample(x, y, color) {
  const offset = (y * sourceSize + x) * 3 + color
  return master[offset]
}

function renderPng(size) {
  // Bilinear filtering avoids jagged borders on iOS and at 512px on Android.
  const stride = 1 + size * 3
  const rows = Buffer.alloc(stride * size)
  for (let y = 0; y < size; y++) {
    const sy = Math.max(0, Math.min(sourceSize - 1, (y + .5) * sourceSize / size - .5))
    const y0 = Math.floor(sy)
    const y1 = Math.min(sourceSize - 1, y0 + 1)
    const wy = sy - y0
    for (let x = 0; x < size; x++) {
      const sx = Math.max(0, Math.min(sourceSize - 1, (x + .5) * sourceSize / size - .5))
      const x0 = Math.floor(sx)
      const x1 = Math.min(sourceSize - 1, x0 + 1)
      const wx = sx - x0
      const offset = y * stride + 1 + x * 3
      for (let color = 0; color < 3; color++) {
        const upper = sample(x0, y0, color) * (1 - wx) + sample(x1, y0, color) * wx
        const lower = sample(x0, y1, color) * (1 - wx) + sample(x1, y1, color) * wx
        rows[offset + color] = Math.round(upper * (1 - wy) + lower * wy)
      }
    }
  }
  const ihdr = Buffer.alloc(13)
  ihdr.writeUInt32BE(size, 0)
  ihdr.writeUInt32BE(size, 4)
  ihdr[8] = 8   // 8 bits per channel
  ihdr[9] = 2   // RGB, fully opaque: required for reliable iOS home screen icons
  return Buffer.concat([
    Buffer.from([137, 80, 78, 71, 13, 10, 26, 10]),
    chunk('IHDR', ihdr),
    chunk('IDAT', deflateSync(rows, { level: 9 })),
    chunk('IEND', Buffer.alloc(0)),
  ])
}

for (const [size, names] of [
  [180, ['alltagshelfer-ah-180.png', 'apple-touch-icon.png']],
  [192, ['alltagshelfer-ah-192.png', 'icon-192.png']],
  [512, ['alltagshelfer-ah-512.png', 'icon-512.png']],
]) {
  const bytes = renderPng(size)
  for (const name of names) {
    writeFileSync(join(dir, name), bytes)
    console.log('Alltagshelfer icon:', name, `${size}x${size}`)
  }
}