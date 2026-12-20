type Watch = {
	src: string | null | undefined;
	set: (broken: boolean) => void;
};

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
