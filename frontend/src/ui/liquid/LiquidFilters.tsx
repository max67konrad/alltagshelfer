/** Effects apply only to decorative highlights, never text or content. */
export default function LiquidFilters() {
  return <svg className="ah-liquid-svg-filters" aria-hidden="true" focusable="false"
      xmlns="http://www.w3.org/2000/svg" width="0" height="0">
    <defs>
      <filter id="ah-liquid-edge-distortion" x="-6%" y="-18%" width="112%" height="136%" colorInterpolationFilters="sRGB">
        <feTurbulence type="fractalNoise" baseFrequency="0.014 0.045" numOctaves="2" seed="8" result="noise"/>
        <feDisplacementMap in="SourceGraphic" in2="noise" scale="9" xChannelSelector="R" yChannelSelector="G"/>
      </filter>
      <filter id="ah-liquid-specular" x="-20%" y="-20%" width="140%" height="140%">
        <feGaussianBlur in="SourceAlpha" stdDeviation="2" result="soft"/>
        <feSpecularLighting in="soft" surfaceScale="3" specularConstant=".55" specularExponent="16" lightingColor="#ffffff" result="specular">
          <fePointLight x="60" y="-80" z="85" />
        </feSpecularLighting>
        <feComposite in="specular" in2="SourceAlpha" operator="in" result="lit"/>
        <feMerge><feMergeNode in="SourceGraphic"/><feMergeNode in="lit"/></feMerge>
      </filter>
    </defs>
  </svg>
}
