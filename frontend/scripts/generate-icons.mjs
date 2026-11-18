/** Generate PWA PNG assets from the same geometry/palette as BrandMark and favicon.
 *  Runs as part of npm run build, no native binary dependencies needed.
 */
import { mkdirSync, writeFileSync } from 'node:fs'
import { join } from 'node:path'
import { deflateSync } from 'node:zlib'
import { fileURLToPath } from 'node:url'

const root = fileURLToPath(new URL('../public/icons/', import.meta.url))
mkdirSync(root, { recursive: true })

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
  const crc = Buffer.alloc(4)
  crc.writeUInt32BE(crc32(Buffer.concat([kind, data])))
  return Buffer.concat([len, kind, data, crc])
}
function insidePolygon(x, y, points) {
  let inside = false
  for (let i = 0, j = points.length - 1; i < points.length; j = i++) {
    const [a, b] = points[i], [c, d] = points[j]
    if ((b > y) !== (d > y) && x < (c - a) * (y - b) / (d - b) + a) inside = !inside
  }
  return inside
}
const sparkle = [
  [48, 23.5], [53.7, 38.3], [68.5, 44], [53.7, 49.7],
  [48, 64.5], [42.3, 49.7], [27.5, 44], [42.3, 38.3],
]
function colorAt(x, y) {
  const dx = Math.min(x, 96 - x)
  const dy = Math.min(y, 96 - y)
  const cx = Math.max(23 - dx, 0)
  const cy = Math.max(23 - dy, 0)
  if (cx * cx + cy * cy > 23 * 23) return [0, 0, 0, 0]
  if (insidePolygon(x, y, sparkle)) return [244, 247, 255, 255]
  for (const [px, py, radius] of [[27, 65, 4.5], [70, 27, 4], [72, 69, 3]]) {
    if ((x - px) ** 2 + (y - py) ** 2 <= radius ** 2) return [216, 224, 255, 255]
  }
  const t = (x + y) / 192
  return [
    Math.round(52 + 49 * t),
    Math.round(74 + 14 * t),
    Math.round(129 + 23 * t),
    255,
  ]
}
function png(size) {
  // Two-by-two supersampling keeps the exported mark clean at PWA icon sizes.
  const rows = Buffer.alloc((size * 4 + 1) * size)
  for (let y = 0; y < size; y++) {
    const offset = y * (size * 4 + 1)
    rows[offset] = 0
    for (let x = 0; x < size; x++) {
      const samples = []
      for (const sy of [0.25, 0.75]) for (const sx of [0.25, 0.75]) {
        samples.push(colorAt((x + sx) * 96 / size, (y + sy) * 96 / size))
      }
      const pos = offset + 1 + x * 4
      for (let c = 0; c < 4; c++) rows[pos + c] = Math.round(samples.reduce((sum, rgba) => sum + rgba[c], 0) / 4)
    }
  }
  const ihdr = Buffer.alloc(13)
  ihdr.writeUInt32BE(size, 0)
  ihdr.writeUInt32BE(size, 4)
  ihdr[8] = 8 // depth
  ihdr[9] = 6 // RGBA
  return Buffer.concat([
    Buffer.from([137, 80, 78, 71, 13, 10, 26, 10]),
    chunk('IHDR', ihdr),
    chunk('IDAT', deflateSync(rows, { level: 9 })),
    chunk('IEND', Buffer.alloc(0)),
  ])
}

for (const [size, name] of [
  [192, 'icon-192.png'], [512, 'icon-512.png'],
  [180, 'apple-touch-icon.png'],
]) {
  writeFileSync(join(root, name), png(size))
  console.log('Generated', name, size + 'px')
}
