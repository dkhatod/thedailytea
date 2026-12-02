/**
 * Why a paper is late or missing (TASK-U0004). The API derives one structured
 * status (`{kind, code, params}`) and notes on the latest edition; this module
 * owns the sentences. An unknown code still gets the catch-all, never silence.
 */
import type { components } from '../api/generated/client';

export type PaperStatusBody = components['schemas']['PaperStatusOut'];
export type StatusReason = components['schemas']['StatusReason'];

export interface StatusMessage {
	code: string;
	headline: string;
	body: string;
	/** A link the reader can follow to act, when there is one. */
	action?: { label: string; href: string };
}

const LOCALE = 'en-US';

function param(reason: StatusReason, key: string): string | null {
	const value = reason.params[key];
	return typeof value === 'string' && value ? value : null;
}

function validDate(iso: string | null): Date | null {
	if (!iso) return null;
	const at = new Date(iso);
	return Number.isFinite(at.getTime()) ? at : null;
}

/** "Monday at 7:00 AM", in the reader's timezone. */
function formatWhen(at: Date, timeZone: string): string {
	const day = new Intl.DateTimeFormat(LOCALE, { weekday: 'long', timeZone }).format(at);
	const clock = new Intl.DateTimeFormat(LOCALE, {
		hour: 'numeric',
		minute: '2-digit',
		timeZone
	}).format(at);
	return `${day} at ${clock}`;
}

function unavailable(ref: string | null): StatusMessage {
	return {
		code: 'unavailable',
		headline: "We can't print this paper right now",
		body:
			"This is a problem on our side, not with your settings, and there's nothing you need to do. " +
			`It has been logged for whoever runs this site.${ref ? ` Reference: ${ref}.` : ''}`
	};
}

/** The message for a paper's status, or null when the paper is on track. */
export function describeStatus(
	status: StatusReason | null | undefined,
	timeZone: string
): StatusMessage | null {
	if (!status) return null;
	switch (status.code) {
		case 'running_late':
			return {
				code: status.code,
				headline: 'Your paper is running late',
				body: "Today's edition is still being put together. It should arrive shortly."
			};
		case 'press_stopped':
			return {
				code: status.code,
				headline: 'The press is stopped',
				body:
					"Papers are not being made right now. Missed editions won't be reprinted; " +
					'the next one will catch you up.'
			};
		case 'edition_failed': {
			const next = validDate(param(status, 'next_compose_at'));
			const due = next ? `Your next edition is due ${formatWhen(next, timeZone)}, or you` : 'You';
			return {
				code: status.code,
				headline: "This edition couldn't be printed",
				body: `Something went wrong putting it together. ${due} can generate one now.`,
				action: { label: 'Generate my paper', href: '/sources' }
			};
		}
		case 'unavailable':
			return unavailable(param(status, 'ref'));
		default:
			// A code this build does not know: still tell the reader something.
			return unavailable(null);
	}
}

/** The sentence for a note on the latest edition, or null for an unknown note. */
export function describeNote(note: StatusReason, timeZone: string): string | null {
	if (note.code !== 'catchup') return null;
	const at = validDate(param(note, 'composed_at'));
	const clock = at
		? new Intl.DateTimeFormat(LOCALE, { hour: 'numeric', minute: '2-digit', timeZone }).format(at)
		: null;
	return clock
		? `Late edition: printed at ${clock}, later than scheduled.`
		: 'Late edition: printed later than scheduled.';
}
