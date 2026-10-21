/**
 * The light engine's GLSL: one fragment shader, two blend passes.
 * Ported from docs/mockups/login/login-final.html (locked final).
 *
 * shade (multiply): the room darkens toward u_amb; the lamp pool protects the
 * card. glow (screen): sun wash from u_sunPos, window mullions, lamp spill
 * around the card. Everything is driven by a single continuous hour (0-24);
 * uniforms tween, so state changes morph instead of snapping.
 */
export const VERT =
	'attribute vec2 a; void main(){ gl_Position = vec4(a,0.,1.); }';

export const FRAG = `precision mediump float;
uniform vec2 u_res; uniform float u_pass;
uniform float u_dark; uniform vec3 u_amb;
uniform vec2 u_sunPos; uniform vec3 u_sunCol;
uniform float u_sun; uniform float u_blinds; uniform float u_sunStr;
uniform vec2 u_cardC; uniform vec2 u_cardHalf; uniform float u_cardR;
uniform float u_lamp; uniform vec3 u_lampCol; uniform float u_lampStr;
uniform float u_shape; uniform vec2 u_lampPos; uniform float u_falloff;
vec2 cardFrame(vec2 p){
  vec2 c = p - u_cardC;
  float co = cos(u_cardR), si = sin(u_cardR);
  return vec2(co*c.x + si*c.y, -si*c.x + co*c.y);
}
float lampGlow(vec2 p){
  float fl = u_falloff;
  vec2 r = cardFrame(p);
  if (u_shape < 0.5) {
    /* circle: round pool centred on the lamp */
    float dc = length(p - u_lampPos) / (u_cardHalf.y * 1.7);
    return 1.0 - smoothstep(mix(0.05, 0.35, fl), mix(0.55, 1.7, fl), dc);
  }
  if (u_shape < 1.5) {
    /* rect: card-aligned box glow */
    float gx = 1.0 - smoothstep(u_cardHalf.x * mix(0.10, 0.40, fl), u_cardHalf.x * mix(1.2, 2.2, fl), abs(r.x));
    float gy = 1.0 - smoothstep(u_cardHalf.y * mix(0.10, 0.40, fl), u_cardHalf.y * mix(1.2, 2.2, fl), abs(r.y));
    return gx * gy;
  }
  if (u_shape < 2.5) {
    /* pool: wide elliptical pool on the desk, shifted below the card */
    vec2 q = (p - u_lampPos) / vec2(u_cardHalf.x * 2.6, u_cardHalf.y * 1.2);
    q.y -= 0.35;
    return 1.0 - smoothstep(mix(0.25, 0.55, fl), mix(1.0, 1.9, fl), length(q));
  }
  /* beam: cone falling from a point above the card */
  vec2 b = p - vec2(u_lampPos.x, u_lampPos.y - u_cardHalf.y * 2.2);
  float sp = mix(0.35, 0.85, fl) * length(b);
  float gx = 1.0 - smoothstep(sp * 0.35, sp, abs(b.x));
  float gy = 1.0 - smoothstep(u_cardHalf.y * 2.4, u_cardHalf.y * 3.2, -b.y);
  return gx * gy;
}
void main(){
  vec2 p = gl_FragCoord.xy;
  vec2 uv = p / u_res;
  float lam = min(u_lamp, 1.0);
  if (u_pass < 0.5) {
    gl_FragColor = vec4(mix(vec3(1.0), u_amb, u_dark * (1.0 - lam * lampGlow(p))), 1.0);
  } else {
    vec3 outc = vec3(0.0);
    vec2 sp = 0.5 + u_sunPos * 0.55;
    vec2 dv = (uv - sp) * vec2(u_res.x / u_res.y, 1.0);
    float sun = u_sun * exp(-2.4 * length(dv));
    /* Window mullions: a soft 4-pane cross falls with the sun, tilted toward it. */
    float tilt = atan(u_sunPos.y, u_sunPos.x) * 0.30;
    float ct = cos(tilt), stt = sin(tilt);
    vec2 wr = vec2(ct*dv.x - stt*dv.y, stt*dv.x + ct*dv.y);
    vec2 d = abs(wr) - 0.42;
    float win = smoothstep(0.05, -0.03, max(d.x, d.y));
    float mull = win * (smoothstep(0.05, 0.0, abs(wr.x)) + smoothstep(0.05, 0.0, abs(wr.y))) * 0.5;
    outc += u_sunCol * sun * u_sunStr * (0.62 + 0.18 * win - 0.40 * mull * u_blinds);
    outc += u_lampCol * (lam * lampGlow(p) * 0.6 * u_lampStr);
    gl_FragColor = vec4(outc, 1.0);
  }
}`;
