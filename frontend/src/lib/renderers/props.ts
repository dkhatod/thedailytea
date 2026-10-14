import type { EditionItem, SectionStyle } from '../layout/types';

/** What every item renderer receives (layout-and-rendering.md §4). */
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
