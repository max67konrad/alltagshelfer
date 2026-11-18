/** CI guard: iOS must receive a real PNG icon, never a text-only A fallback. */
import { readFileSync } from 'node:fs'
import { fileURLToPath } from 'node:url'
import assert from 'node:assert/strict'

const path = name => fileURLToPath(new URL('../dist/icons/' + name, import.meta.url))
const signature = Buffer.from([137, 80, 78, 71, 13, 10, 26, 10])

for (const [name, dimension] of [
  ['alltagshelfer-ah-180.png', 180],
  ['alltagshelfer-ah-192.png', 192],
  ['alltagshelfer-ah-512.png', 512],
  ['apple-touch-icon.png', 180],
]) {
  const file = readFileSync(path(name))
  assert.ok(file.subarray(0, 8).equals(signature), name + ': invalid PNG')
  assert.equal(file.readUInt32BE(16), dimension, name + ': invalid width')
  assert.equal(file.readUInt32BE(20), dimension, name + ': invalid height')
  assert.equal(file[25], 2, name + ': expected opaque RGB PNG')
  assert.ok(file.length > 6000, name + ': unexpectedly tiny placeholder')
  console.log('Verified '+name+': '+dimension+'x'+dimension)
}
const version = JSON.parse(readFileSync(new URL('../package.json', import.meta.url), 'utf8')).version
const html = readFileSync(new URL('../dist/index.html', import.meta.url), 'utf8')
const manifest = JSON.parse(readFileSync(new URL('../dist/manifest.webmanifest', import.meta.url), 'utf8'))
assert.ok(html.includes('rel="apple-touch-icon"'))
assert.ok(html.includes('/icons/alltagshelfer-ah-180.png?v=' + version))
assert.ok(manifest.icons.some(icon => icon.src.includes('/alltagshelfer-ah-192.png')))
assert.ok(manifest.icons.some(icon => icon.src.includes('/alltagshelfer-ah-512.png')))
console.log('PWA icon links and iOS touch icon verified')
