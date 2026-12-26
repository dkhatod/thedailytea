   
                                                                        
                                                                         
                                                                       
   
export const CLOTH: Record<string, 1> = {
	wine: 1, brick: 1, teal: 1, navy: 1, forest: 1,
	olive: 1, plum: 1, umber: 1, ochre: 1
};
export const CLOTH_KEYS = Object.keys(CLOTH);
export const CLOTHS = [
	'#b5382a', '#7d2a3a', '#a4472d', '#b9832f', '#c9a64a', '#8a9c62',
	'#6f917a', '#7a6a2c', '#2f5d62', '#2f4f86', '#6b4a35', '#8a4f6b'
];

export const hexFg = (h: string): string => {
	const n = parseInt(h.slice(1), 16);
	const [r, g, b] = [n >> 16 & 255, n >> 8 & 255, n & 255].map((v) => {
		v /= 255;
		return v <= 0.03928 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4;
	});
	const lum = 0.2126 * r + 0.7152 * g + 0.0722 * b;
	return lum > 0.35 ? '#2a1a10' : '#fbf9f4';
};
export const isHex = (k: string): boolean => /^#[0-9a-f]{6}$/i.test(k || '');
export const cx = (k: string): string => {
	if (isHex(k)) return `--c:${k};--cf:${hexFg(k)}`;
	if (k === 'all') return '--c:var(--all-c);--cf:var(--all-cf)';
	k = CLOTH[k] ? k : 'umber';
	return `--c:var(--k-${k});--cf:var(--kf-${k})`;
};
export const clothKeyFor = (s: string): string => {
	let h = 7;
	for (const c of s) h = (h * 31 + c.charCodeAt(0)) >>> 0;
	return CLOTH_KEYS[h % CLOTH_KEYS.length];
};
                                                                             
export const defaultClothFor = (sectionId: string, index: number): string =>
	CLOTH_KEYS[(index * 2 + sectionId.length) % CLOTH_KEYS.length];
