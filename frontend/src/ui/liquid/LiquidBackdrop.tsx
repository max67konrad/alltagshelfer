import { useEffect, useRef } from 'react'
import { APPEARANCE_CHANGED, loadAppearance } from '../../appearance'

/**
 * A single GPU pass draws an animated environment behind the interface.
 * UI text and controls are NOT drawn on canvas, so accessibility stays native.
 * No libraries, network requests or captured screen pixels.
 */
const VERTEX = `#version 300 es
precision highp float;
void main() {
  vec2 position = vec2(float((gl_VertexID << 1) & 2), float(gl_VertexID & 2));
  gl_Position = vec4(position * 2.0 - 1.0, 0.0, 1.0);
}
`
const FRAGMENT = `#version 300 es
precision highp float;
uniform vec2 u_resolution;
uniform vec2 u_pointer;
uniform float u_time;
uniform float u_light;
out vec4 frag;

float softDisk(vec2 p, vec2 center, float radius) {
  vec2 d = p - center;
  return exp(-dot(d, d) / radius);
}

void main() {
  vec2 uv = gl_FragCoord.xy / max(u_resolution, vec2(1.0));
  vec2 p = (uv - 0.5) * vec2(u_resolution.x / u_resolution.y, 1.0);
  float t = u_time * 0.15;
  float drift = sin(t * 0.55 + uv.y * 2.5);
  vec2 a = vec2(-0.42 + 0.16 * sin(t * 0.62), 0.28 + 0.07 * cos(t));
  vec2 b = vec2(0.62 + 0.16 * cos(t * 0.38), -0.24 + 0.10 * sin(t * 0.48));
  vec2 c = vec2((u_pointer.x - 0.5) * 0.88, (0.5 - u_pointer.y) * 0.42);
  float bloomA = softDisk(p, a, 0.19);
  float bloomB = softDisk(p, b, 0.24);
  float bloomC = softDisk(p, c, 0.28) * 0.46;
  float ripple = sin(12.0 * p.x + 8.5 * p.y + t * 1.4 + drift)
               * sin(9.0 * p.y - 6.4 * p.x - t * 0.9);
  float caustic = (0.5 + 0.5 * ripple) * (bloomA + bloomB) * 0.12;
  vec3 darkBase = mix(vec3(0.029, 0.043, 0.092), vec3(0.064, 0.103, 0.173), uv.y);
  vec3 lightBase = mix(vec3(0.93, 0.955, 0.997), vec3(0.976, 0.983, 1.0), uv.y);
  vec3 darkTint = vec3(0.23, 0.36, 0.65) * bloomA
                + vec3(0.28, 0.24, 0.57) * bloomB
                + vec3(0.13, 0.37, 0.46) * bloomC;
  vec3 lightTint = vec3(0.64, 0.75, 0.95) * bloomA
                 + vec3(0.72, 0.68, 0.93) * bloomB
                 + vec3(0.67, 0.83, 0.91) * bloomC;
  vec3 color = mix(darkBase + darkTint * 0.47,
                   lightBase - lightTint * 0.24,
                   u_light);
  color += mix(vec3(0.12, 0.17, 0.33), vec3(0.12, 0.18, 0.24), u_light) * caustic;
  float edge = 1.0 - smoothstep(0.65, 1.2, length(p) * 0.52);
  color *= mix(0.975, 1.0, edge);
  frag = vec4(clamp(color, 0.0, 1.0), 1.0);
}
`

function compile(gl: WebGL2RenderingContext, type: number, source: string): WebGLShader | null {
  const shader = gl.createShader(type)
  if (!shader) return null
  gl.shaderSource(shader, source)
  gl.compileShader(shader)
  if (!gl.getShaderParameter(shader, gl.COMPILE_STATUS)) {
    gl.deleteShader(shader)
    return null
  }
  return shader
}

export default function LiquidBackdrop() {
  const canvasRef = useRef<HTMLCanvasElement>(null)

  useEffect(() => {
    const canvas = canvasRef.current
    if (!canvas) return
    const gl = canvas.getContext('webgl2', {
      alpha: false, antialias: false, depth: false, stencil: false,
      preserveDrawingBuffer: false, powerPreference: 'high-performance',
    })
    if (!gl) return
    const vertex = compile(gl, gl.VERTEX_SHADER, VERTEX)
    const fragment = compile(gl, gl.FRAGMENT_SHADER, FRAGMENT)
    if (!vertex || !fragment) {
      if (vertex) gl.deleteShader(vertex)
      if (fragment) gl.deleteShader(fragment)
      return
    }
    const program = gl.createProgram()
    if (!program) { gl.deleteShader(vertex); gl.deleteShader(fragment); return }
    gl.attachShader(program, vertex)
    gl.attachShader(program, fragment)
    gl.linkProgram(program)
    gl.deleteShader(vertex)
    gl.deleteShader(fragment)
    if (!gl.getProgramParameter(program, gl.LINK_STATUS)) {
      gl.deleteProgram(program)
      return
    }
    gl.useProgram(program)
    const resolution = gl.getUniformLocation(program, 'u_resolution')
    const pointerUniform = gl.getUniformLocation(program, 'u_pointer')
    const clockUniform = gl.getUniformLocation(program, 'u_time')
    const lightUniform = gl.getUniformLocation(program, 'u_light')
    const pointer = { x: 0.55, y: 0.28 }
    let frame = 0
    let running = true
    let lastFrame = -Infinity
    let lastScrollAt = -Infinity
    let glassQuality = loadAppearance().glass
    canvas.style.display = glassQuality === 'reduced' ? 'none' : 'block'
    const motionQuery = window.matchMedia('(prefers-reduced-motion: reduce)')
    const systemThemeQuery = window.matchMedia('(prefers-color-scheme: dark)')

    function updateSize() {
      if (!canvas || !gl) return
      const dpr = Math.min(window.devicePixelRatio || 1, glassQuality === 'immersive' ? 2 : 1.25)
      const width = Math.max(1, Math.round(window.innerWidth * dpr))
      const height = Math.max(1, Math.round(window.innerHeight * dpr))
      if (canvas.width !== width || canvas.height !== height) {
        canvas.width = width
        canvas.height = height
        gl.viewport(0, 0, width, height)
      }
    }
    function onPointer(event: PointerEvent) {
      // Touch movement is already used for page scrolling; don't waste frames
      // updating decorative pointer lighting under the user's finger.
      if (event.pointerType === 'touch') return
      pointer.x = event.clientX / Math.max(window.innerWidth, 1)
      pointer.y = event.clientY / Math.max(window.innerHeight, 1)
    }
    function render(time: number) {
      if (!running || !gl || !canvas) return
      if (glassQuality === 'reduced' || document.visibilityState === 'hidden') {
        frame = 0
        return
      }
      // Large iOS backdrop blurs compete for GPU time while the user scrolls.
      // Keep the shader alive but draw much less often during scroll momentum.
      const isScrolling = time - lastScrollAt < 180
      const interval = isScrolling ? 1000 / 12 : glassQuality === 'immersive' ? 1000 / 60 : 1000 / 30
      if (time - lastFrame >= interval || motionQuery.matches) {
        lastFrame = time
        updateSize()
        gl.useProgram(program)
        gl.uniform2f(resolution, canvas.width, canvas.height)
        gl.uniform2f(pointerUniform, pointer.x, pointer.y)
        gl.uniform1f(clockUniform, motionQuery.matches ? 0 : time / 1000)
        const light = document.documentElement.dataset.ahTheme === 'light'
          || (document.documentElement.dataset.ahTheme === undefined && !systemThemeQuery.matches)
        gl.uniform1f(lightUniform, light ? 1 : 0)
        gl.drawArrays(gl.TRIANGLES, 0, 3)
      }
      if (!motionQuery.matches) frame = window.requestAnimationFrame(render)
    }
    function restart() {
      window.cancelAnimationFrame(frame)
      lastFrame = -Infinity
      if (!running) return
      frame = window.requestAnimationFrame(render)
    }
    const onVisibility = () => {
      if (document.visibilityState === 'visible') restart()
      else window.cancelAnimationFrame(frame)
    }
    const onScroll = () => { lastScrollAt = performance.now() }
    const onAppearance = () => {
      glassQuality = loadAppearance().glass
      canvas.style.display = glassQuality === 'reduced' ? 'none' : 'block'
      restart()
    }
    const onRestore = () => restart()
    window.addEventListener('pointermove', onPointer, { passive: true })
    window.addEventListener('resize', restart, { passive: true })
    // Capture nested chat/calendar scrolling, not only the document itself.
    document.addEventListener('scroll', onScroll, { capture: true, passive: true })
    window.addEventListener(APPEARANCE_CHANGED, onAppearance)
    document.addEventListener('visibilitychange', onVisibility)
    motionQuery.addEventListener?.('change', restart)
    systemThemeQuery.addEventListener?.('change', restart)
    canvas.addEventListener('webglcontextrestored', onRestore)
    restart()
    return () => {
      running = false
      window.cancelAnimationFrame(frame)
      window.removeEventListener('pointermove', onPointer)
      window.removeEventListener('resize', restart)
      document.removeEventListener('scroll', onScroll, true)
      window.removeEventListener(APPEARANCE_CHANGED, onAppearance)
      document.removeEventListener('visibilitychange', onVisibility)
      motionQuery.removeEventListener?.('change', restart)
      systemThemeQuery.removeEventListener?.('change', restart)
      canvas.removeEventListener('webglcontextrestored', onRestore)
      gl.deleteProgram(program)
    }
  }, [])

  return <canvas ref={canvasRef} className="ah-liquid-backdrop" aria-hidden="true" />
}
