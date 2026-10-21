/**
 * The reader hides ad and CTA blocks that survived ingest (TASK-DK0042).
 *
 * Ingest prunes labelled sponsor blocks once, at fetch time; what escapes it
 * are the unlabeled tails — "Subscribe to …", "Sponsor a Newsletter", platform
 * link lists, cross-promos — which read like prose and are stored in the body.
 * The paper mostly never prints those tails (the composer places a bounded
 * part), but the reader prints the whole body, so the ads show up there.
 *
 * This filter is display-side only: it returns the stored body indexes to
 * hide. It never renumbers, so marks (ADR-0014) and the newspaper's measured
 * ranges stay aligned with the stored blocks.
 *
 * Precision first, in two tiers:
 * - strong signals hide anywhere (a sponsor label, an exact CTA command, a
 *   platform link list) — an editorial body never *is* one of these;
 * - medium signals hide only in the tail zone (the last 40% of the body),
 *   because a mid-article paragraph may quote or discuss the same words.
 * An anchor and a signal together hide anywhere: an anchored block that also
 * carries a subscription signal is the promo, and quoted prose carries one or
 * the other, not both. Three or more signals also hide anywhere: a block that
 * stacks that many is the promo itself.
 */
import type { BodyBlock } from '../layout/types';

/** A block this long or shorter may be judged an ad by its whole text. */
const STRONG_MAX_CHARS = 160;
const MEDIUM_MAX_CHARS = 400;
/** The tail zone starts at this fraction of the body. */
const TAIL_FRACTION = 0.6;

/** Strong: the block *is* the ad, wherever it sits. */
const STRONG_PATTERNS: RegExp[] = [
	/\ba message from (our |the )?sponsors?\b/i,
	/\b(brought to you|supported by) (by )?(our |the )?(sponsors?|advertisers?|readers|patrons)\b/i,
	/\blike\s*[&and]\s*subscribe\b/i,
	/^sponsor\s+(a|this|the|our)\b/i,
	/\bspoken\s+word\s+ad\b/i,
	// An exact command: the whole block is "Subscribe", "Subscribe now",
	// "Subscribe to The Ankler". One verb, one target, nothing else — so the
	// target is short. "Subscribe to our sister newsletter for more" is a
	// sentence, not a command; it is a medium signal, hidden in the tail only.
	/^subscribe(\s+to\s+\S.{0,18})?[.!]?\s*$/i,
	/^subscribe\s+now[.!]?\s*$/i,
	// A platform link list: two or more platform names joined by | · / &
	/\b(youtube|apple|spotify|rss|anchor|beacons?|podcast)\b[\s|·/&+-]*\|\s*\b(youtube|apple|spotify|rss|anchor|beacons?)\b/i,
	// A label heading that only introduces a promo link list.
	/^(following|elsewhere|links|more)[.!:]?\s*$/i
];

/** Medium signals, counted inside one tail-zone block. */
const SIGNALS: RegExp[] = [
	/\b(subscribe|subscribing)\b/i,
	/\bsubstack\b/i,
	/\bpledge(d|s)?\b/i,
	/\bpass(ed)? (it|this) along\b/i,
	/\bshare(d|s)? (this|it)\b/i,
	/\bsupport (us|this|the|my)\b/i,
	/\bfor more\b/i,
	/\bsigned up\b/i,
	/\bpodcasts?\b.{0,40}\b(chart|new episode|tour)\b/i,
	/\bfollow\b.{0,30}\b(instagram|twitter|threads|tiktok|youtube|substack)\b/i
];

/** Anchors: one of these plus any one signal is enough in the tail zone. */
const ANCHORS: RegExp[] = [
	/\bif (you|this) (enjoyed|enjoy|liked|found|loved)\b/i,
	/\bis (made |very )?possible by\b/i,
	/\bmore of my (essays|posts|writing|work|episodes|newsletters)\b/i,
	/\bfor more\b.{0,60}\b(follow|subscribe|sign up|read|listen)\b/i
];

/** An image block is an ad when its alt says so (short alts only). */
const AD_ALT = /\b(sponsored|sponsorship|advertisement|advert|promo|commercial)\b/i;

/**
 * A picture this wide against its height is a strip, not a photograph: a banner
 * ad or a section divider. The composer draws one as a thin line, never as a
 * picture (page_contract.figure_kind: `RULE_MIN_ASPECT`), so the reader must not
 * inflate it to the column measure either.
 */
const BANNER_MIN_ASPECT = 8;
/** `1503x65` in a file name or a CDN path. Anchored on the last path segment. */
const DIMENSIONS = /(\d{2,5})x(\d{2,5})(?=[^0-9x]|$)/;
/** A divider that states no size at all: its name is the only hint there is. */
const DECORATION = /line-?break|divider|separator|ornament|flourish/i;

function textOf(block: BodyBlock): string | null {
	if (block.kind === 'paragraph' || block.kind === 'heading' || block.kind === 'quote') {
		return block.text;
	}
	return null;
}

/** The picture's source size: the stated one, else the size its URL names. */
function imageSize(block: Extract<BodyBlock, { kind: 'image' }>): [number, number] | null {
	const { width, height } = block;
	if (typeof width === 'number' && typeof height === 'number' && width > 0 && height > 0) {
		return [width, height];
	}
	const path = block.url.split('?', 1)[0].split('/').pop() ?? '';
	const match = DIMENSIONS.exec(path);
	return match ? [Number(match[1]), Number(match[2])] : null;
}

/** True for a banner strip or a divider: a decoration, never a photograph. */
function isStrip(block: Extract<BodyBlock, { kind: 'image' }>): boolean {
	const size = imageSize(block);
	if (size) return size[0] / size[1] >= BANNER_MIN_ASPECT;
	return DECORATION.test(block.url.split('?', 1)[0].split('/').pop() ?? '');
}

/** True when one of `patterns` matches `text`. */
function matches(text: string, patterns: RegExp[]): boolean {
	return patterns.some((pattern) => pattern.test(text));
}

/**
 * The stored body indexes the reader should not draw.
 * Hidden blocks keep their indexes: marks and ranges stay aligned.
 */
export function adBlockIndexes(blocks: readonly BodyBlock[]): Set<number> {
	const hidden = new Set<number>();
	if (blocks.length === 0) return hidden;
	const tailFrom = Math.floor(blocks.length * TAIL_FRACTION);

	blocks.forEach((block, index) => {
		if (block.kind === 'image') {
			const alt = block.alt ?? '';
			if (alt.length > 0 && alt.length <= 80 && AD_ALT.test(alt)) hidden.add(index);
			else if (isStrip(block)) hidden.add(index);
			return;
		}
		const text = textOf(block);
		if (text === null || text.trim() === '') return;

		if (text.length <= STRONG_MAX_CHARS && matches(text, STRONG_PATTERNS)) {
			hidden.add(index);
			return;
		}
		const signals = SIGNALS.filter((signal) => signal.test(text)).length;
		const anchored = matches(text, ANCHORS);
		if (anchored && signals > 0) {
			hidden.add(index);
			return;
		}
		if (signals >= 3) {
			hidden.add(index);
			return;
		}
		if (index < tailFrom || text.length > MEDIUM_MAX_CHARS) return;

		if (anchored || signals >= 2) hidden.add(index);
	});
	return hidden;
}
