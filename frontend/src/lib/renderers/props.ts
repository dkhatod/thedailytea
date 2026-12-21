import type { EditionItem, SectionStyle } from '../layout/types';

// why: what every item renderer receives · docs/composition-engine.md
export interface ItemProps {
	item: EditionItem;
	/** The section's presentation style; renderers size themselves from it. */
	style: SectionStyle;
	/** Owner's timezone, so times are not the server's. */
	timezone: string;
	/** The edition's local date, to decide time-of-day versus date. */
	localDate: string;
	/** How many of the page's six columns the story spans (its text is set in that many). */
	span?: number;
}
