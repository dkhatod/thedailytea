   
                                                                            
                                                                      
                                                            
   
export function nextDelivery(
	days: readonly number[],
	time: string,
	now: Date = new Date()
): { text: string; rel: string } | null {
	if (!days.length) return null;
	const [hh, mm] = time.split(':').map(Number);
	for (let i = 0; i < 8; i++) {
		const d = new Date(now);
		d.setDate(now.getDate() + i);
		d.setHours(hh, mm, 0, 0);
		if (days.includes(d.getDay()) && d > now) {
			const diff = +d - +now;
			const h = Math.floor(diff / 36e5);
			const m = Math.round((diff % 36e5) / 6e4);
			const when = d.toLocaleDateString('en-GB', { weekday: 'short', day: 'numeric', month: 'short' });
			const t = d.toLocaleTimeString('en-US', { hour: 'numeric', minute: '2-digit' })
				.replace(' AM', ' am').replace(' PM', ' pm');
			return {
				text: `${when}, about ${t}`,
				rel: h >= 24 ? `in ${Math.floor(h / 24)} d ${h % 24} h` : h ? `in ${h} h ${m} min` : `in ${m} min`
			};
		}
	}
	return null;
}

const WL = ['Sunday', 'Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday'];

export function saysLine(days: readonly number[], time: string): string {
	const o = [1, 2, 3, 4, 5, 6, 0].filter((i) => days.includes(i));
	const [H, M] = time.split(':').map(Number);
	const t = `${H % 12 || 12}:${String(M).padStart(2, '0')} ${H >= 12 ? 'pm' : 'am'}`;
	if (!o.length) return 'No paper will come. Tap a house to choose a day.';
	if (o.length === 7) return `A paper every day at ${t}.`;
	const names = o.map((i) => WL[i]);
	return `A paper on ${names.length > 1 ? names.slice(0, -1).join(', ') + ' and ' + names.at(-1) : names[0]} at ${t}.`;
}

export function timeOfDayHour(h: number): number {
	return h;
}

                                                                          
export function snapHour(h: number): number {
	return Math.max(0, Math.min(23.75, Math.round(h * 4) / 4));
}

export function hourToTime(h: number): string {
	const hh = Math.floor(h);
	const mm = Math.round((h % 1) * 60);
	return `${String(hh).padStart(2, '0')}:${String(mm).padStart(2, '0')}`;
}

export function timeToHour(t: string): number {
	const [a, b] = t.split(':').map(Number);
	return a + b / 60;
}
