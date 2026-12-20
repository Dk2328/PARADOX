import type { MeshStandardMaterial } from 'three'

// A single instance attribute describes a whole wall. The shader draws the
// repeating details at the pixel level, leaving silhouettes to real geometry.
export const surface = {
  solid: 0, curtain: 1, apartments: 2, ribbon: 3, storefront: 4, louvre: 5, offices: 6,
  photovoltaic: 7, membrane: 8,
} as const

const varyings = /* glsl */ `
  varying vec3 facadePosition;
  varying vec3 facadeNormal;
  varying vec2 facadeUV;
  varying vec4 facade; // columns, floors, surface type, seed
`

const vertex = /* glsl */ `
  facadePosition = (instanceMatrix * vec4(position, 1.0)).xyz;
  facadeNormal = normalize(mat3(instanceMatrix) * normal);
  facadeUV = uv;
  float span = abs(normal.x) > 0.5 ? length(instanceMatrix[2].xyz) : length(instanceMatrix[0].xyz);
  facade = vec4(max(1.0, floor(span / design.x + 0.5)), design.yzw);
`

const functions = /* glsl */ `
  float facadeHash(vec2 p) {
    vec3 q = fract(p.xyx * vec3(0.1031, 0.1030, 0.0973));
    q += dot(q, q.yzx + 33.33);
    return fract((q.x + q.y) * q.z);
  }

  float boxMask(vec2 p, vec2 halfSize, vec2 aa) {
    vec2 m = 1.0 - smoothstep(halfSize - aa, halfSize + aa, abs(p));
    return m.x * m.y;
  }

  // A virtual skyline projected onto an adjacent street wall approximates
  // parallax in the glazing without a render target for each face.
  vec3 cityReflection(vec3 ray) {
    vec3 target = facadePosition + ray * (38.0 / max(0.5, dot(facadeNormal, ray)));
    float x = dot(target, vec3(facadeNormal.z, 0.0, -facadeNormal.x));
    float neighbour = facadeHash(vec2(floor(x / 21.0), facade.w));
    float roof = 4.0 + 39.0 * neighbour;
    vec3 sky = mix(vec3(0.39, 0.66, 0.84), vec3(0.08, 0.21, 0.42), smoothstep(0.0, 0.80, ray.y));
    float line = 0.76 + 0.24 * smoothstep(0.0, 0.25, fract(target.y / 3.6));
    vec3 street = mix(vec3(0.02, 0.04, 0.055), vec3(0.135, 0.21, 0.25), neighbour) * line;
    float cloud = 0.86 + 0.11 * sin(0.28 * target.y + 0.18 * x);
    float facing = 0.83 + dot(facadeNormal, vec3(0.28, 0.0, -0.16));
    return mix(street, sky * cloud, smoothstep(roof - 1.0, roof + 2.0, target.y)) * facing;
  }

  void shadeFacade(inout vec3 paint, inout vec3 glow, out float glazing) {
    glazing = 0.0;
    // Ground contact darkening and a little grain on horizontal surfaces.
    float ao = mix(0.50, 1.0, smoothstep(-1.0, 12.0, facadePosition.y));
    paint *= ao;
    float kind = floor(facade.z + 0.5);
    vec2 grid = facadeUV * facade.xy;
    vec2 p = fract(grid) - 0.5;
    vec2 footprint = fwidth(grid);
    vec2 aa = clamp(footprint * 0.56, vec2(0.001), vec2(0.4));
    if (abs(facadeNormal.y) > 0.5) {
      if (kind == 7.0) {
        float cell = boxMask(p, vec2(0.462), aa);
        paint = mix(vec3(0.26, 0.31, 0.35), paint, cell);
        glazing = cell;
        return;
      }
      if (kind == 8.0) {
        float edge = max(abs(facadeUV.x - 0.5), abs(facadeUV.y - 0.5));
        paint *= 1.0 - 0.47 * smoothstep(0.41, 0.50, edge);
        paint *= 0.81 + 0.19 * boxMask(p, vec2(0.49), aa);
        paint *= 0.96 + 0.08 * facadeHash(floor(facadePosition.xz * 5.0));
      }
      return;
    }
    if (kind == 0.0 || kind >= 7.0) return;
    float level = facadeHash(vec2(floor(grid.y), facade.w));
    float unit = facadeHash(floor(grid) + facade.w + facadeNormal.xz);
    bool tower = kind == 1.0;
    bool home = kind == 2.0;
    bool ribbon = kind == 3.0;
    bool shop = kind == 4.0;
    if (kind == 5.0) {
      float detail = 1.0 - smoothstep(0.24, 0.65, footprint.y);
      paint *= 0.75 + detail * 0.24 * sin(p.y * 6.283185);
      return;
    }

    vec2 opening = vec2(0.40, 0.32);
    if (home) opening = vec2(0.30, 0.285);
    if (tower) opening = vec2(0.476, 0.39);
    if (ribbon) opening = vec2(0.47, 0.30);
    if (shop) opening = vec2(0.476, 0.448);
    if (home || ribbon) p.y -= 0.022;

    float frame = boxMask(p, opening + vec2(0.035, 0.025), aa);
    float pane = boxMask(p, opening, aa);
    float reveal = boxMask(p + vec2(0.014, 0.026), opening, aa);
    if (home || shop || kind == 6.0) {
      float divider = 1.0 - smoothstep(0.014 - aa.x, 0.014 + aa.x, abs(p.x));
      pane *= 1.0 - 0.86 * divider;
    }
    vec3 tint = (tower || shop) ? paint : mix(vec3(0.052, 0.102, 0.145), paint, 0.05);
    if (tower || shop) {
      // Opaque spandrel glass between storeys, bright aluminium at each joint.
      paint *= mix(0.43, 0.94, smoothstep(0.0, 0.13, abs(p.y) - 0.38));
      float sill = smoothstep(0.482 - aa.y, 0.482 + aa.y, abs(p.y));
      paint = mix(paint, vec3(0.42, 0.49, 0.5), 0.64 * sill);
    } else {
      float seam = smoothstep(0.485 - aa.y, 0.485 + aa.y, abs(p.y));
      paint *= (0.94 + 0.08 * level) * (1.0 - 0.29 * seam);
    }

    vec3 trim = (tower || shop) ? vec3(0.20, 0.255, 0.29) : vec3(0.047, 0.056, 0.064);
    paint = mix(paint, trim, frame);
    vec3 eye = normalize(facadePosition - cameraPosition);
    vec3 ray = reflect(eye, facadeNormal);
    float grazing = pow(1.0 - clamp(dot(ray, facadeNormal), 0.0, 1.0), 3.0);
    vec3 glass = tint * (0.12 + 0.30 * level + unit * 0.13);
    float blind = smoothstep(0.27 - aa.y, 0.27 + aa.y, p.y + unit * 0.42);
    blind *= step(0.70, unit) * (home ? 0.63 : 0.21);
    glass = mix(glass, vec3(0.43, 0.41, 0.36), blind);
    paint = mix(paint, glass * (0.48 + 0.52 * reveal), pane);
    vec3 reflection = cityReflection(ray) * (0.32 + 0.57 * grazing);
    vec3 warm = vec3(0.35, 0.21, 0.09) * step(0.981, unit);
    glow += (reflection * (0.64 + 0.36 * level) + warm) * pane * ao * (home ? 0.53 : 1.0);
    glazing = pane;
  }
`

/** Keep Three's normal shadow, fog, antialiasing and colour pipeline intact. */
export const applyFacade: MeshStandardMaterial['onBeforeCompile'] = shader => {
  shader.vertexShader = 'attribute vec4 design;\n' + varyings + shader.vertexShader
    .replace('#include <begin_vertex>', '#include <begin_vertex>\n' + vertex)
  shader.fragmentShader = varyings + functions + shader.fragmentShader
    .replace('#include <color_fragment>', `
      #include <color_fragment>
      float glazing;
      shadeFacade(diffuseColor.rgb, totalEmissiveRadiance, glazing);
    `)
    .replace('#include <roughnessmap_fragment>', `
      #include <roughnessmap_fragment>
      roughnessFactor = mix(roughnessFactor, 0.24, glazing);
    `)
}
