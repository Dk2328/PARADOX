import { useMemo } from 'react'
import { Color, MathUtils, Vector2 } from 'three'
import type { Building } from '../model'

// One surface per station. All distances below are in screen-scaled metres
// before the camera tilt. The contact shadow follows the rotated footprint.
export function ChamberPlatform({ building, radius, scale, x, z, accent }: {
  building: Building, radius: number, scale: number, x: number, z: number, accent: string
}) {
  const uniforms = useMemo(() => ({
    radius: { value: radius },
    accent: { value: new Color(accent) },
    spacing: { value: Math.max(8, 5 * scale) },
    center: { value: new Vector2(x, -z) },
    footprint: { value: new Vector2(building.width, building.depth).multiplyScalar(scale / 2) },
    angle: { value: MathUtils.degToRad(building.rotation) },
  }), [building, radius, scale, x, z, accent])

  return <mesh rotation-x={-Math.PI / 2} position-y={-0.1}>
    <planeGeometry args={[radius * 2.28, radius * 2.28]}/>
    <shaderMaterial uniforms={uniforms} transparent depthWrite={false}
      vertexShader={`
        varying vec2 point;
        void main() {
          point = position.xy;
          gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.);
        }
      `}
      fragmentShader={`
        varying vec2 point;
        uniform vec3 accent;
        uniform vec2 center, footprint;
        uniform float radius, spacing, angle;

        float stroke(float d, float size) {
          float aa = max(0.25, fwidth(d) * 0.55);
          return 1.0 - smoothstep(size - aa, size + aa, abs(d));
        }

        void main() {
          float r = length(point);
          float d = r - radius;
          vec2 p = mat2(cos(angle), -sin(angle), sin(angle), cos(angle)) * (point - center);
          float shadow = exp(-length(max(abs(p) - footprint, 0.0)) * 0.21);
          vec2 line = abs(fract(point / spacing + 0.5) - 0.5) * spacing;
          float grid = stroke(min(line.x, line.y), 0.38);
          float axis = stroke(min(abs(point.x), abs(point.y)), 0.62);
          float floorMask = 1.0 - smoothstep(-1.0, 1.0, d);
          float rim = stroke(d, 0.96);
          float band = stroke(d + 5.5, 0.50);
          float bearing = atan(point.y, point.x + 0.00001);
          float tick = stroke(sin(24.0 * bearing), 0.12) * stroke(d + 3.0, 1.45);
          vec3 base = vec3(0.018, 0.025, 0.042) + accent * (0.040 + 0.052 * grid + 0.044 * axis);
          base *= 1.0 - 0.84 * shadow;
          vec3 color = mix(accent * 0.28, base, floorMask);
          color += accent * (rim * 0.78 + band * 0.21 + tick * 0.32);
          float alpha = max(rim, max(floorMask, 0.48 * exp(-abs(d) * 0.22)));
          gl_FragColor = vec4(color, alpha * (1.0 - smoothstep(1.03, 1.14, r / radius)));
          #include <colorspace_fragment>
        }
      `}/>
  </mesh>
}
