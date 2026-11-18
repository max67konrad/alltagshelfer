import test from 'node:test'
import assert from 'node:assert/strict'
import {
  parseAppearance,
  resolveAppearanceTheme,
  DEFAULT_APPEARANCE,
} from '../src/appearance.ts'

test('default visual preferences are safe and system-aware', () => {
  assert.deepEqual(parseAppearance(null), DEFAULT_APPEARANCE)
  assert.deepEqual(parseAppearance(undefined), DEFAULT_APPEARANCE)
  assert.deepEqual(parseAppearance([]), DEFAULT_APPEARANCE)
})

test('invalid stored values never turn into CSS or executable settings', () => {
  assert.deepEqual(parseAppearance({ theme: '<script>', glass: 'ultra' }), DEFAULT_APPEARANCE)
  assert.deepEqual(parseAppearance({ theme: 'light', glass: 'reduced', other: 'ignored' }), {
    theme: 'light',
    glass: 'reduced',
  })
})

test('system preference follows light or dark operating-system settings', () => {
  assert.equal(resolveAppearanceTheme('system', true), 'dark')
  assert.equal(resolveAppearanceTheme('system', false), 'light')
})

test('explicit selection overrides operating-system theme', () => {
  assert.equal(resolveAppearanceTheme('dark', false), 'dark')
  assert.equal(resolveAppearanceTheme('light', true), 'light')
})

test('partial values are migrated to defaults without exceptions', () => {
  assert.deepEqual(parseAppearance({ theme: 'dark' }), {
    theme: 'dark',
    glass: 'immersive',
  })
  assert.deepEqual(parseAppearance({ glass: 'reduced' }), {
    theme: 'system',
    glass: 'reduced',
  })
})

test('immersive and balanced glass modes round-trip safely', () => {
  assert.deepEqual(parseAppearance({theme: 'dark', glass: 'immersive'}), {theme: 'dark', glass: 'immersive'})
  assert.deepEqual(parseAppearance({theme: 'light', glass: 'balanced'}), {theme: 'light', glass: 'balanced'})
})
