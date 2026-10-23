/** Intrinsic geometry and opacity only: never scale live text (notably on Gecko). */
const duration = 240;
const easing = 'cubic-bezier(.2,.7,.2,1)';
const reduced = () => matchMedia('(prefers-reduced-motion: reduce)').matches;

export function intrinsicSize(node: HTMLElement) {
	const content = node.firstElementChild as HTMLElement;
	let height = node.getBoundingClientRect().height;
	let animation: Animation | undefined;
	let initial = true;
	const observer = new ResizeObserver(() => {
		const target = content.getBoundingClientRect().height + 2; // card border
		// Hydration hides the no-JS JSON panel; that is setup, not a user transition.
		if (initial) { height = target; initial = false; return; }
		const from = animation ? node.getBoundingClientRect().height : height;
		animation?.cancel();
		height = target;
		if (reduced() || Math.abs(target - from) < 1) return;
		const next = node.animate([{ height: `${from}px` }, { height: `${target}px` }], { duration, easing });
		animation = next;
		void next.finished.then(() => {
			if (animation === next) { next.cancel(); animation = undefined; }
		}, () => {});
	});
	observer.observe(content);
	return () => { observer.disconnect(); animation?.cancel(); };
}

export function panelMotion(node: HTMLElement) {
	const panels = Array.from(node.children) as HTMLElement[];
	let animations: Animation[] = [];
	let current = -1;
	let generation = 0;
	function settle(index: number) {
		panels.forEach((panel, i) => {
			panel.hidden = i !== index;
			panel.style.removeProperty('position');
			panel.style.removeProperty('inset');
			panel.style.removeProperty('width');
		});
		animations.forEach((animation) => animation.cancel());
		animations = [];
	}
	return {
		show(index: number) {
			if (index === current) return;
			const first = current === -1;
			const opacities = panels.map((panel) => panel.hidden ? 0 : Number(getComputedStyle(panel).opacity));
			animations.forEach((animation) => animation.cancel());
			animations = [];
			current = index;
			const token = ++generation;
			panels.forEach((panel, i) => {
				panel.inert = i !== index;
				panel.setAttribute('aria-hidden', String(i !== index));
			});
			if (first || reduced()) { settle(index); return; }
			panels.forEach((panel, i) => {
				panel.hidden = false;
				panel.style.position = i === index ? 'relative' : 'absolute';
				panel.style.inset = '0';
				panel.style.width = '100%';
				animations.push(panel.animate([{ opacity: opacities[i] }, { opacity: i === index ? 1 : 0 }], { duration, easing, fill: 'both' }));
			});
			void Promise.all(animations.map((animation) => animation.finished)).then(() => {
				if (token === generation) settle(index);
			}, () => {});
		},
		destroy() { generation++; animations.forEach((animation) => animation.cancel()); }
	};
}
