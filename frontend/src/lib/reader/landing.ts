/**
 * Where an open on an item lands: the one owner of the rule, read by every
 * surface that can open one (a stage tap, a keypress on a focused title, the
 * article button, the resume link, a curated primitive). The item's own data
 * states the answer, so a new plugin type lands without an engine edit — the
 * same shape as the backend's facet adapters, where a type absent from the
 * table reads the generic keys and prints (docs/connect-spotify.md: "Every
 * item this plugin prints links to its `open.spotify.com` page").
 *
 * The rule has two words and one default:
 *
 * - `video` and `audio` — the pair `page.ts`'s `mediaOf` already reads as
 *   "a media panel" — live on a platform. Their story is the source's own
 *   page, so an open goes there: a video to YouTube, a show to Spotify.
 * - a source may declare `open_at: source` when its own page has the story
 *   and the paper holds only a summary, regardless of its item type.
 * - everything else is read inside the paper, in the overlay. A type with no
 *   url is still honest there: the overlay says the text is unavailable
 *   instead of pretending to be a link.
 */
import type { EditionItem } from '../layout/types';

/** What activating an item does: read it in the paper, or go to its platform. */
export type ItemLanding =
	| { kind: 'reader' }
	| { kind: 'external'; url: string };

/** The item types whose story is the source's own page. */
const PLATFORM_TYPES = new Set(['video', 'audio']);

export function landingOf(item: EditionItem): ItemLanding {
	if ((item.openAt === 'source' || PLATFORM_TYPES.has(item.type)) && item.url) {
		try {
			const url = new URL(item.url);
			if (url.protocol === 'https:' || url.protocol === 'http:') {
				return { kind: 'external', url: item.url };
			}
		} catch {
			// An invalid source URL cannot be opened safely.
		}
	}
	return { kind: 'reader' };
}

/**
 * Leave the paper for a platform's own page. A new tab keeps the edition open
 * behind it, the same as every other external link the paper prints (the
 * Door and the "Read at source" link), and `noopener` keeps the platform from
 * reading the window that sent it. A non-gesture open (the resume link on
 * load) can be blocked; the paper stays where it was either way.
 */
export function openLanding(landing: ItemLanding): void {
	if (landing.kind !== 'external') return;
	window.open(landing.url, '_blank', 'noopener,noreferrer');
}