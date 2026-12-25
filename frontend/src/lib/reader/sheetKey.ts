export function sheetKeyOf(target: Element | null): string {
	if (!target) return '';
	const named = target.closest?.('[data-sheet], [data-page]') ?? null;
	if (!named) return '';
	const direct = named.getAttribute('data-sheet');
	if (direct) return direct;
	const wrapper = named.closest?.('[data-sheet]') ?? null;
	return wrapper?.getAttribute('data-sheet') ?? named.getAttribute('data-page') ?? '';
}
