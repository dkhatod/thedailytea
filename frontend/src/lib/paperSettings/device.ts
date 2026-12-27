   
                                                                        
                                                                        
                                                  
  
                                                                        
                                                                       
                                                                            
                                                                       
                           
   
import type { ShelfRule } from './rules';

export type AppearanceMode = 'auto' | 'day' | 'night';
export type TextSize = 's' | 'm' | 'l' | 'xl';
export const PALETTES = ['aizome', 'home', 'hojicha', 'sencha', 'falcon'] as const;
export type Palette = (typeof PALETTES)[number];

                                                                         
                                                                         
                                                                  
                                                                           
export interface DeviceSection {
	id: string;
	name: string;
	                                                    
	parentId: string;
	                                                                         
	real?: boolean;
}

export interface DeviceExtras {
	                                                                      
	clothByTop: Record<string, string>;
	rules: ShelfRule[];
	later: Record<string, { why: 'look' | 'fix' }>;
	deviceSections: DeviceSection[];
	                                                                             
	deviceDesk: Record<string, string>;
	ap: AppearanceMode;
	pal: Palette;
	text: TextSize;
	collapsed: boolean;
}

export const defaultExtras = (): DeviceExtras => ({
	clothByTop: {},
	rules: [],
	later: {},
	deviceSections: [],
	deviceDesk: {},
	ap: 'auto',
	pal: 'aizome',
	text: 'm',
	collapsed: false
});

const keyFor = (slug: string) => `paper-settings-device:v1:${slug}`;

export function loadExtras(slug: string): DeviceExtras {
	if (typeof window === 'undefined') return defaultExtras();
	try {
		const raw = window.localStorage.getItem(keyFor(slug));
		if (!raw) return defaultExtras();
		const parsed = JSON.parse(raw) as Partial<DeviceExtras>;
		const d = defaultExtras();
		return {
			clothByTop: parsed.clothByTop ?? d.clothByTop,
			rules: Array.isArray(parsed.rules) ? parsed.rules : d.rules,
			later: parsed.later ?? d.later,
			deviceSections: Array.isArray(parsed.deviceSections) ? parsed.deviceSections : d.deviceSections,
			deviceDesk: parsed.deviceDesk ?? d.deviceDesk,
			ap: parsed.ap === 'day' || parsed.ap === 'night' ? parsed.ap : 'auto',
			pal: (PALETTES as readonly string[]).includes(parsed.pal ?? '') ? (parsed.pal as Palette) : 'aizome',
			text: (['s', 'm', 'l', 'xl'] as string[]).includes(parsed.text ?? '') ? (parsed.text as TextSize) : 'm',
			collapsed: parsed.collapsed === true
		};
	} catch {
		return defaultExtras();
	}
}

export function saveExtras(slug: string, extras: DeviceExtras): void {
	if (typeof window === 'undefined') return;
	try {
		window.localStorage.setItem(keyFor(slug), JSON.stringify(extras));
	} catch {                                                               }
}
