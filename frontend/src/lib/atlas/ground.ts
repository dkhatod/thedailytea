/**
 * The painted ground: rag paper, tea washes, dried rims, contour and shoal
 * lines. One fragment shader reads the field grids and draws the whole sheet,
 * so the picture is a pure function of (evidence, date, theme, view).
 *
 * The animated layer is this shader; everything that must stay crisp (names,
 * rivers, landmarks) is vector on top of it. The print path rasterises this
 * same shader at paper size, so screen and print agree.
 */
import { MAX_CHANNELS, type FieldGrid } from './field';

const VERT = `#version 300 es
in vec2 aPos; out vec2 vUv;
void main(){ vUv = vec2(aPos.x*0.5+0.5, 0.5-aPos.y*0.5); gl_Position = vec4(aPos,0.,1.); }`;

const FRAG = `#version 300 es
precision highp float;
in vec2 vUv; out vec4 o;
uniform sampler2D uS0, uS1, uS2, uST;
uniform vec4 uView;       // world x0, y0, w, h shown
uniform vec4 uGrid;       // world x0, y0, cell, 0
uniform vec2 uGridSize;   // texels
uniform vec3 uHue[${MAX_CHANNELS}];
uniform vec3 uPaper, uInk;
uniform float uNight, uIso, uPx, uSeed, uMute;
uniform vec2 uCup;

float h21(vec2 p){ p = fract(p*vec2(123.34, 456.21)); p += dot(p, p+45.32); return fract(p.x*p.y); }
float vn(vec2 p){ vec2 i=floor(p), f=fract(p); f=f*f*(3.-2.*f);
  return mix(mix(h21(i),h21(i+vec2(1,0)),f.x), mix(h21(i+vec2(0,1)),h21(i+vec2(1,1)),f.x), f.y); }
float fbm(vec2 p){ float a=.5, s=0.; for(int i=0;i<5;i++){ s+=a*vn(p); p=p*2.03+vec2(17.1,9.7); a*=.5; } return s; }

vec2 guv(vec2 wp){ return (wp - uGrid.xy) / (uGrid.z * uGridSize); }
float dens(vec2 wp){ vec2 uv = guv(wp);
  vec4 a=texture(uS0,uv), b=texture(uS1,uv), c=texture(uS2,uv);
  return dot(a,vec4(1.))+dot(b,vec4(1.))+dot(c,vec4(1.)); }

void main(){
  vec2 wp = uView.xy + vUv*uView.zw;
  // Organic coast: warp where we read the land, not where we paint.
  vec2 q = vec2(fbm(wp*0.011+uSeed), fbm(wp*0.011+uSeed+7.7));
  vec2 q2 = vec2(fbm(wp*0.031+uSeed+3.), fbm(wp*0.031+uSeed+9.));
  vec2 wq = wp + (q-.5)*96. + (q2-.5)*30.;
  vec2 uv = guv(wq);
  vec4 a=texture(uS0,uv), b=texture(uS1,uv), c=texture(uS2,uv); vec2 s=texture(uST,uv).xy;
  float D = dot(a,vec4(1.))+dot(b,vec4(1.))+dot(c,vec4(1.));
  D += (fbm(wp*0.045+3.3)-.5)*0.10;               // ragged coast at close range
  float st = clamp(s.x/max(s.y,1e-4), 0., 1.);

  // tint: weighted mix of the shelves' pigments
  vec3 tint = vec3(0.); float wsum = 0.;
  for(int i=0;i<${MAX_CHANNELS};i++){
    float w = i<4 ? a[i] : (i<8 ? b[i-4] : c[i-8]);
    tint += uHue[i]*w; wsum += w;
  }
  tint /= max(wsum,1e-4);

  // rag paper
  vec3 paper = uPaper;
  float mott = fbm(wp*0.004+11.)*.6 + fbm(wp*0.022)*.4;
  paper *= 1. + (mott-.5)*.06;
  float fib = vn(wp*vec2(1.9,0.06)+5.) + vn(wp*vec2(0.06,1.9)+9.) - 1.;
  paper += fib*.020*(1.-uNight*.5);
  paper += (h21(floor(gl_FragCoord.xy))-.5)*.014;

  float aa = fwidth(D)*1.1 + .004;
  float T = uIso;
  float land = smoothstep(T-aa, T+aa, D);
  float core = smoothstep(T, T+1.4, D);
  float rim = (1.-smoothstep(T, T+.30, D))*land;
  float dep = (.26 + .64*st) * (.78 + .22*(1.-core*.7));

  vec3 wash;
  if(uNight < .5){
    vec3 tt = mix(tint, tint*tint*1.25, .30);
    wash = paper * mix(vec3(1.), tt, clamp(dep*.92,0.,1.));
    wash *= 1. - rim*.46*(.55+.45*st);                          // the dried edge
    wash *= 1. - (fbm(wp*.55)-.5)*.18*land;                     // pigment granulation
    float cloud = fbm(wp*.017+uSeed*2.);
    wash *= 1. + (cloud-.5)*.34*land;                           // uneven wash
    float bl = smoothstep(.56,.575,fbm(wp*.026+5.)); float bl2 = smoothstep(.575,.60,fbm(wp*.026+5.));
    wash *= 1. + (bl*.10 - (bl-bl2)*.16)*land;                  // backruns
  } else {
    wash = paper + tint*dep*.62*(.65+.35*core);
    wash += tint*rim*.16;
    wash *= 1. - (fbm(wp*.55)-.5)*.10;
  }
  vec3 col = mix(paper, wash, land*(1.-uMute*.62));

  // hillshade from the density: the brewing is relief
  float e = uGrid.z*1.3;
  float gx = dens(wq+vec2(e,0.)) - dens(wq-vec2(e,0.));
  float gy = dens(wq+vec2(0.,e)) - dens(wq-vec2(0.,e));
  vec3 n = normalize(vec3(-gx*1.5, -gy*1.5, 1.));
  float sh = dot(n, normalize(vec3(-.55,-.65,.52))) - .52;
  col *= 1. + clamp(sh*(uNight<.5 ? .85 : .6), -.22, .22)*land;

  // contour lines inside, shoal lines outside, one coast line between
  float fw = fwidth(D) + 1e-5;
  float cx = (D-T)/.34;
  float cl = 1. - smoothstep(0., 1.3, abs(fract(cx-.5)-.5)/(fw/.34));
  cl *= 1. - smoothstep(.45, 1.1, fw/.34);                       // lines melt away where they would crowd
  col = mix(col, uInk, cl*step(T+.10,D)*(.10+.12*st)*land*(1.-uNight*.4));
  float sx = (T-D)/.052;
  float sl = 1. - smoothstep(0., 1.3, abs(fract(sx-.5)-.5)/(fw/.052));
  float sfade = clamp(1.-sx/4.6,0.,1.); sfade*=sfade;
  col = mix(col, uInk, sl*step(.6,sx)*step(sx,4.6)*sfade*.30*(1.-land));
  float cs = 1. - smoothstep(0., 1.5, abs(D-T)/fw);
  float cvar = .55 + .45*vn(wp*.07+uSeed);                      // the pen presses harder in places
  col = mix(col, uInk, cs*.50*cvar);
  // pigment that has crept a little way into the paper beyond the coast
  float halo = smoothstep(T-.16, T-.01, D)*(1.-land);
  col = mix(col, col*mix(vec3(1.), tint, uNight<.5 ? .5 : 0.), halo*.22*(uNight<.5?1.:0.));

  // a cup ring set down on the sheet
  float rr = length(wp-uCup) + (fbm(wp*.09+2.)-.5)*7.;
  float ringBody = smoothstep(3.4, 0., abs(rr-64.))*.55 + smoothstep(1.4, 0., abs(rr-66.))*.5;
  float arc = smoothstep(-.35,.45, sin(atan(wp.y-uCup.y, wp.x-uCup.x)+1.3));   // an open arc, like a real ring
  col *= mix(vec3(1.), uNight<.5 ? vec3(.74,.60,.44) : vec3(1.12,1.0,.8), ringBody*arc*.35);

  // paper edge falloff / lamp pool
  vec2 vv = vUv-.5;
  if(uNight<.5) col *= 1. - .16*pow(length(vv)*1.35, 2.6);
  else col *= mix(.52, 1.12, smoothstep(.95, .0, length(vUv-vec2(.40,.44))*1.35));

  o = vec4(col, 1.);
}`;

export interface HueSet { colors: string[]; paper: string; ink: string }

const rgb = (hex: string): [number, number, number] => {
	const n = parseInt(hex.slice(1), 16);
	return [(n >> 16 & 255) / 255, (n >> 8 & 255) / 255, (n & 255) / 255];
};

export class Ground {
	private gl: WebGL2RenderingContext;
	private prog: WebGLProgram;
	private tex: WebGLTexture[] = [];
	private gridSize = [0, 0];
	private u: Record<string, WebGLUniformLocation | null> = {};
	private hues: Float32Array = new Float32Array(MAX_CHANNELS * 3);
	private paper: [number, number, number] = [.96, .94, .89];
	private ink: [number, number, number] = [.12, .1, .08];
	night = 0;
	mute = 0;
	view: [number, number, number, number] = [0, 0, 1, 1];
	grid: { x0: number; y0: number; cell: number } = { x0: 0, y0: 0, cell: 4 };
	iso = .30;
	seed = 3.7;
	cup: [number, number] = [0, 0];

	constructor(private canvas: HTMLCanvasElement) {
		const gl = canvas.getContext('webgl2', { antialias: false, preserveDrawingBuffer: true, premultipliedAlpha: false });
		if (!gl) throw new Error('webgl2 unavailable');
		this.gl = gl;
		const mk = (type: number, src: string) => {
			const sh = gl.createShader(type)!;
			gl.shaderSource(sh, src);
			gl.compileShader(sh);
			if (!gl.getShaderParameter(sh, gl.COMPILE_STATUS)) throw new Error(gl.getShaderInfoLog(sh) ?? 'shader');
			return sh;
		};
		this.prog = gl.createProgram()!;
		gl.attachShader(this.prog, mk(gl.VERTEX_SHADER, VERT));
		gl.attachShader(this.prog, mk(gl.FRAGMENT_SHADER, FRAG));
		gl.linkProgram(this.prog);
		if (!gl.getProgramParameter(this.prog, gl.LINK_STATUS)) throw new Error(gl.getProgramInfoLog(this.prog) ?? 'link');
		gl.useProgram(this.prog);
		const buf = gl.createBuffer();
		gl.bindBuffer(gl.ARRAY_BUFFER, buf);
		gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([-1, -1, 3, -1, -1, 3]), gl.STATIC_DRAW);
		const loc = gl.getAttribLocation(this.prog, 'aPos');
		gl.enableVertexAttribArray(loc);
		gl.vertexAttribPointer(loc, 2, gl.FLOAT, false, 0, 0);
		for (const n of ['uS0', 'uS1', 'uS2', 'uST', 'uView', 'uGrid', 'uGridSize', 'uHue', 'uPaper', 'uInk', 'uNight', 'uIso', 'uPx', 'uSeed', 'uCup', 'uMute']) this.u[n] = gl.getUniformLocation(this.prog, n);
		for (let i = 0; i < 4; i++) {
			const t = gl.createTexture()!;
			gl.bindTexture(gl.TEXTURE_2D, t);
			gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.LINEAR);
			gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, gl.LINEAR);
			gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE);
			gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE);
			this.tex.push(t);
		}
	}

	setPalette(p: HueSet, night: boolean) {
		p.colors.slice(0, MAX_CHANNELS).forEach((c, i) => this.hues.set(rgb(c), i * 3));
		this.paper = rgb(p.paper);
		this.ink = rgb(p.ink);
		this.night = night ? 1 : 0;
	}

	upload(g: FieldGrid) {
		const gl = this.gl;
		const data = [g.shelf[0], g.shelf[1], g.shelf[2], g.steep];
		data.forEach((d, i) => {
			gl.activeTexture(gl.TEXTURE0 + i);
			gl.bindTexture(gl.TEXTURE_2D, this.tex[i]);
			gl.pixelStorei(gl.UNPACK_ALIGNMENT, 1);
			gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA16F, g.w, g.h, 0, gl.RGBA, gl.FLOAT, d);
		});
		this.gridSize = [g.w, g.h];
		this.grid = { x0: g.x0, y0: g.y0, cell: g.cell };
	}

	draw() {
		const gl = this.gl, c = this.canvas;
		gl.viewport(0, 0, c.width, c.height);
		gl.useProgram(this.prog);
		for (let i = 0; i < 4; i++) {
			gl.activeTexture(gl.TEXTURE0 + i);
			gl.bindTexture(gl.TEXTURE_2D, this.tex[i]);
		}
		gl.uniform1i(this.u.uS0, 0); gl.uniform1i(this.u.uS1, 1); gl.uniform1i(this.u.uS2, 2); gl.uniform1i(this.u.uST, 3);
		gl.uniform4f(this.u.uView, ...this.view);
		gl.uniform4f(this.u.uGrid, this.grid.x0, this.grid.y0, this.grid.cell, 0);
		gl.uniform2f(this.u.uGridSize, this.gridSize[0] || 1, this.gridSize[1] || 1);
		gl.uniform3fv(this.u.uHue, this.hues);
		gl.uniform3f(this.u.uPaper, ...this.paper);
		gl.uniform3f(this.u.uInk, ...this.ink);
		gl.uniform1f(this.u.uNight, this.night);
		gl.uniform1f(this.u.uIso, this.iso);
		gl.uniform1f(this.u.uPx, this.view[2] / c.width);
		gl.uniform1f(this.u.uSeed, this.seed);
		gl.uniform1f(this.u.uMute, this.mute);
		gl.uniform2f(this.u.uCup, ...this.cup);
		gl.drawArrays(gl.TRIANGLES, 0, 3);
	}
}
