/**
 * Make a native `<dialog>` modal after hydration (TASK-DK0104).
 *
 * The server renders `<dialog open>`, which is non-modal, so the surface is
 * visible before the script runs and a refresh never shows a blank veil. This
 * promotes it, locks the page behind it, and gives focus back to whatever opened
 * it — including on Escape, where the closing path already ran.
 */
export function modalAttach(node: HTMLDialogElement) {
	const trigger = document.activeElement as HTMLElement | null;
	const root = document.documentElement;
	const overflow = root.style.overflow;
	const gutter = root.style.scrollbarGutter;
	root.style.scrollbarGutter = 'stable';
	root.style.overflow = 'hidden';
	node.close();
	node.showModal();
	return () => {
		node.close();
		root.style.overflow = overflow;
		root.style.scrollbarGutter = gutter;
		if (trigger?.isConnected) trigger.focus({ preventScroll: true });
	};
}
