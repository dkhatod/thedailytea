                                                                               
                                                                          
                                                        
                                                                                
                                                                           
                                                                                
import { cx } from './cloth';

export { cx };

export const VIG: Record<string,string> = {
  lamp: `<circle class="c" cx="152" cy="74" r="58"/><path class="c" d="M36 74 24 128h56L68 74z"/><rect class="b" x="108" y="36" width="88" height="58" rx="5"/><path class="a" d="M140 52v28l26-14z"/><rect class="a" x="52" y="74" width="4" height="52"/><path class="a" d="M32 74l12-36h20l12 36z"/><rect class="a" x="38" y="124" width="32" height="5" rx="2.5"/><rect class="b" x="118" y="106" width="68" height="20" rx="3"/><rect class="a" x="130" y="98" width="22" height="9" rx="2"/>`,
  books: `<circle class="c" cx="128" cy="68" r="58"/><rect class="b" x="40" y="104" width="130" height="22" rx="2"/><rect class="a" x="52" y="84" width="104" height="20" rx="2"/><rect class="b" x="60" y="66" width="92" height="18" rx="2"/><path class="l" d="M62 104v22M72 84v20M72 66v18M148 84v20"/><rect class="a" x="176" y="68" width="16" height="58" rx="2" transform="rotate(10 184 126)"/><path class="a" d="M96 40h26v26H96z"/><path class="sa" d="M122 46q12 0 12 9t-12 7"/><path class="sb" d="M104 32q-5-8 0-14M114 32q5-8 0-14"/>`,
  radio: `<circle class="c" cx="136" cy="72" r="58"/><rect class="a" x="48" y="58" width="124" height="68" rx="10"/><circle class="b" cx="88" cy="92" r="24"/><path class="l" d="M72 82h32M70 92h36M72 102h32"/><circle class="b" cx="142" cy="80" r="10"/><rect class="b" x="128" y="102" width="30" height="6" rx="3"/><path class="sa" d="M150 58 180 18"/><circle class="b" cx="196" cy="62" r="5"/><circle class="b" cx="184" cy="46" r="3.5"/>`,
  house: `<circle class="c" cx="140" cy="72" r="58"/><path class="a" d="M52 126V72l48-38 48 38v54z"/><rect class="a" x="122" y="34" width="12" height="24"/><path class="b" d="M88 126v-24a12 12 0 0 1 24 0v24z"/><rect class="b" x="62" y="86" width="16" height="16" rx="2"/><rect class="b" x="122" y="86" width="16" height="16" rx="2"/><circle class="b" cx="188" cy="98" r="22"/><rect class="a" x="186" y="114" width="4" height="14"/><path class="sb" d="M130 28q-6-8 0-14"/>`,
  pot: `<circle class="c" cx="122" cy="72" r="58"/><ellipse class="a" cx="100" cy="98" rx="40" ry="30"/><path class="a" d="M80 72h40a6 6 0 0 0-6-8H86a6 6 0 0 0-6 8z"/><circle class="a" cx="100" cy="58" r="5"/><path class="a" d="M136 90q22-6 32-32-4 26-26 44z"/><path class="sa" d="M64 86q-28-2-26 16t30 14"/><path class="b" d="M152 106h32l-3 20h-26z"/><rect class="b" x="146" y="124" width="44" height="4" rx="2"/><path class="sb" d="M168 98q-5-8 0-14M178 98q5-8 0-14"/>`,
  tray: `<circle class="c" cx="124" cy="72" r="58"/><rect class="b" x="58" y="56" width="68" height="62" rx="3" transform="rotate(-9 92 88)"/><rect class="a" x="82" y="46" width="72" height="66" rx="3" transform="rotate(4 118 79)"/><path class="l" d="M94 62h44M94 72h34M94 82h40" transform="rotate(4 118 79)"/><rect class="b" x="106" y="60" width="62" height="58" rx="3" transform="rotate(12 137 89)"/><path class="a" d="M42 98h136l-10 28H52z"/>`,
  later: `<circle class="c" cx="124" cy="68" r="58"/><rect class="a" x="72" y="102" width="104" height="24" rx="3"/><circle class="a" cx="124" cy="62" r="40"/><circle class="b" cx="124" cy="62" r="33"/><path class="sa" d="M124 62V40M124 62l16 9" style="stroke:var(--cc)"/><path class="sa" d="M124 62V40M124 62l16 9" style="stroke:var(--cc);stroke-width:4"/><rect class="b" x="102" y="98" width="44" height="4"/><circle class="c" cx="186" cy="108" r="12"/><path class="sb" d="M186 94q-5-8 0-14"/>`,
  lens: `<circle class="c" cx="124" cy="72" r="58"/><rect class="b" x="60" y="50" width="86" height="72" rx="3" transform="rotate(-5 103 86)"/><path class="l" d="M74 66h50M74 78h40M74 90h46" transform="rotate(-5 103 86)"/><circle class="c" cx="142" cy="78" r="26"/><circle class="sa" cx="142" cy="78" r="26" style="stroke-width:6"/><path class="sa" d="m162 98 24 26" style="stroke-width:10"/>`,
};

export const vigSVG = (k: string): string => `<svg viewBox="0 0 220 130" preserveAspectRatio="xMaxYMax meet">${VIG[k] || VIG.pot}<rect class="a" x="0" y="127" width="220" height="3"/></svg>`;

export const vigKey = (deskId: string, name: string): string => {
  if (deskId === 'all' || deskId === 'unsorted') return 'tray';
  if (deskId === 'attention') return 'lens';
  if (deskId === 'later') return 'later';
  const s = (name || '').toLowerCase();
  if (/cit|build|arch|house|home|garden|soil/.test(s)) return 'house';
  if (/watch|video|film|anime|tv|youtube|cinema/.test(s)) return 'lamp';
  if (/read|book|long|write|essay|news/.test(s)) return 'books';
  if (/listen|podcast|music|radio|audio/.test(s)) return 'radio';
  return 'pot';
};

export const HOUSES: {wall:string;roof:number;chim?:number}[] = [
  { wall: 'brick', roof: 0, chim: 1 }, { wall: 'ochre', roof: 1 }, { wall: 'teal', roof: 2 }, { wall: 'plum', roof: 0 },
  { wall: 'forest', roof: 1, chim: 1 }, { wall: 'navy', roof: 2 }, { wall: 'wine', roof: 0, chim: 1 },
];

export const wallPath = (r: number) => r === 0 ? 'M10 128V60L50 22l40 38v68z' : r === 1 ? 'M10 128V46h80v82z' : 'M10 128V62Q50 6 90 62v66z';

export function houseSVG(h: {wall:string;roof:number;chim?:number}, on: boolean) {
  const win = (x: number) => `${on ? `<circle cx="${x + 9}" cy="83" r="17" class="glow"/>` : ''}<rect x="${x}" y="72" width="18" height="22" rx="2" class="gl"/><path d="M${x + 9} 72v22M${x} 83h18" stroke="var(--rk)" stroke-width="1.6"/>`;
  return `<svg viewBox="0 0 100 130" aria-hidden="true" class="${on ? 'lit' : ''}" style="--w:var(--k-${h.wall})">
    ${h.chim && h.roof !== 2 ? `<rect x="68" y="${h.roof === 1 ? 30 : 16}" width="11" height="26" fill="var(--rk)"/>${on ? `<path class="smoke" d="M73 ${h.roof === 1 ? 26 : 12}q-7-7 0-14" />` : ''}` : ''}
    <path d="${wallPath(h.roof)}" fill="var(--w)" stroke="var(--rk)" stroke-width="2.6" stroke-linejoin="round"/>
    ${h.roof === 1 ? `<rect x="5" y="40" width="90" height="10" rx="2" fill="var(--rk)"/><path d="M12 50h76l-4 10H16z" fill="var(--cf-s)" opacity=".5"/>` : ''}
    ${win(16)}${win(66)}
    <path d="M40 128v-26a10 10 0 0 1 20 0v26z" fill="var(--hd)" stroke="var(--rk)" stroke-width="2.6" stroke-linejoin="round"/><circle cx="55" cy="112" r="1.6" fill="#f3d78a"/>
    ${on ? `<rect class="pap" x="30" y="121" width="19" height="7" rx="1" transform="rotate(-7 40 124)"/>` : ''}
  </svg>`;
}


export const skyFor = (h: number): [string,string] => h < 5 || h >= 20.5 ? ['#1c2742', '#33426b'] : h < 7.5 ? ['#f3c9a0', '#f7e3c4'] : h < 17 ? ['#bcd8e4', '#e6f0f0'] : ['#f0b27a', '#f8d9a8'];
export const isNight = (h: number): boolean => h < 5 || h >= 20.5;

export const RIDER = `<svg class="rig" viewBox="0 0 250 150" aria-hidden="true"><g fill="none" stroke="var(--rk)" stroke-width="3" stroke-linecap="round" stroke-linejoin="round"><g class="wheel wf"><circle cx="196" cy="112" r="31"/><path d="M196 81V143M165 112H227M174 90L218 134M218 90L174 134" stroke-width="1.2"/></g><g class="wheel wb"><circle cx="50" cy="112" r="31"/><path d="M50 81V143M19 112H81M28 90L72 134M72 90L28 134" stroke-width="1.2"/></g><path d="M50 112L104 112L94 64L50 112M94 64L170 64L104 112M170 64L196 112"/><path d="M170 64L166 50L184 48"/><path d="M84 60H104" stroke-width="5"/></g><g class="bobber" stroke="var(--rk)" stroke-width="2" stroke-linejoin="round" stroke-linecap="round"><path d="M96 58L116 92L106 120" fill="none" stroke="#3f2417" stroke-width="8"/><path d="M96 58L136 28" fill="none" stroke="#a4472d" stroke-width="14"/><path class="satchel" d="M98 50L80 60L88 84L110 76Z" style="fill:var(--cc)"/><rect x="76" y="46" width="18" height="9" rx="2" fill="#fbf9f4" transform="rotate(-24 85 50)"/><rect x="84" y="44" width="18" height="9" rx="2" fill="#efe6d2" transform="rotate(-8 93 48)"/><path d="M136 30L156 42L168 50" fill="none" stroke="#a4472d" stroke-width="7"/><circle cx="147" cy="15" r="10" fill="#e8c4a0"/><g class="cap"><path d="M136 12Q147 -2 159 11L168 13L136 15Z" fill="#3f2417"/></g><g class="throw-arm"><path d="M140 30L162 50L172 56" fill="none" stroke="#a4472d" stroke-width="7"/><circle cx="173" cy="56" r="4.5" fill="#e8c4a0"/><g class="mug" transform="translate(173 56) scale(1.45) translate(-173 -56)"><path d="M167 41h12v9a6 6 0 0 1-12 0z" fill="#fbf9f4" stroke="#2a1a10" stroke-width="2"/><path d="M179 44q6 0 5 4.5t-5 3" fill="none" stroke="#2a1a10" stroke-width="2"/><path class="steam" d="M171 37q-3-4 0-8M175 37q3-4 0-9" fill="none" stroke="#fbf9f4" stroke-width="1.6" opacity=".9"/></g></g></g></svg>`;
