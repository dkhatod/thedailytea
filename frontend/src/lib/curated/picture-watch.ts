type Watch = {
	src: string | null | undefined;
	set: (broken: boolean) => void;
};

type MaskWatch = {
	src: string | null | undefined;
	set: (broken: boolean) => void;
};

export function watchMask(_node: HTMLElement, watch: MaskWatch) {
	let current = watch.src;
	let token = 0;
	const probe = (src: string | null | undefined) => {
		const mine = ++token;
		if (!src) {
			watch.set(false);
			return;
		}
		const image = new Image();
		image.onload = () => {
			if (mine === token) watch.set(false);
		};
		image.onerror = () => {
			if (mine === token) watch.set(true);
		};
		image.src = src;
	};
	probe(current);
	return {
		update(next: MaskWatch) {
			watch = next;
			if (next.src === current) return;
			current = next.src;
			probe(current);
		},
		destroy() {
			token += 1;
		}
	};
}

export function watchImage(node: HTMLElement, watch: Watch) {
	let current = watch.src;
	const fail = (event: Event) => {
		const target = event.target as HTMLElement | null;
		if (target?.tagName === 'IMG') watch.set(true);
	};
	const check = () => {
		const image = node.querySelector('img');
		if (image?.complete && image.naturalWidth === 0) watch.set(true);
	};
	node.addEventListener('error', fail, true);
	check();
	return {
		update(next: Watch) {
			watch = next;
			if (next.src === current) return;
			current = next.src;
			watch.set(false);
			queueMicrotask(check);
		},
		destroy() {
			node.removeEventListener('error', fail, true);
		},
	};
}
