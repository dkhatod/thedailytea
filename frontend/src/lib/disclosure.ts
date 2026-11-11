/**
 * A popover inside a `<details>` cannot paint outside it.
 *
 * The desk animates a group's height open and closed, and a height animation
 * needs `overflow: clip` on `::details-content` — otherwise the content spills
 * over the group while the box grows. That clip also cuts off a suggestion list
 * that hangs below its field, which is how the tag and source pickers work.
 *
 * The clip is only needed while the height moves. By the time a popover is open
 * the height is settled, so the popover asks the nearest disclosure to lift it:
 * the disclosure sets `data-content-clip="off"`, and its own stylesheet reacts.
 * A count keeps two popovers in one group from lifting the clip from under each
 * other.
 *
 * The element carrying this action names nothing: any overlay inside a
 * disclosure gets the same treatment, including a future menu.
 */
const openByHost = new WeakMap<HTMLElement, number>();

export function liftDisclosureClip(node: HTMLElement) {
	const host = node.closest('details');
	if (!host) return;

	const open = (openByHost.get(host) ?? 0) + 1;
	openByHost.set(host, open);
	host.dataset.contentClip = 'off';

	return {
		destroy() {
			const left = (openByHost.get(host) ?? 1) - 1;
			openByHost.set(host, left);
			// The last popover out restores the clip, so the next close still animates.
			if (left <= 0) delete host.dataset.contentClip;
		}
	};
}
