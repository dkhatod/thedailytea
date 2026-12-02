import { describe, expect, it } from 'vitest';
import { describeNote, describeStatus, type StatusReason } from './status';

const reason = (code: string, params: Record<string, unknown> = {}): StatusReason => ({
	kind: 'paper_status',
	code,
	params
});

describe('describeStatus', () => {
	it('is null when the paper is on track', () => {
		expect(describeStatus(null, 'UTC')).toBeNull();
		expect(describeStatus(undefined, 'UTC')).toBeNull();
	});

	it('says a late paper is still being put together', () => {
		const message = describeStatus(reason('running_late', { slot: '2026-11-06T07:00:00+00:00' }), 'UTC');
		expect(message?.headline).toBe('Your paper is running late');
		expect(message?.body).toMatch(/still being put together/);
		expect(message?.action).toBeUndefined();
	});

	it('says the press is stopped and missed editions are not reprinted', () => {
		const message = describeStatus(reason('press_stopped'), 'UTC');
		expect(message?.headline).toBe('The press is stopped');
		expect(message?.body).toMatch(/won't be reprinted/);
	});

	it('names the next edition in the reader timezone and offers to generate one', () => {
		const message = describeStatus(
			reason('edition_failed', { next_compose_at: '2026-11-09T12:00:00+00:00' }),
			'America/New_York'
		);
		expect(message?.headline).toBe("This edition couldn't be printed");
		expect(message?.body).toContain('Your next edition is due Monday at 7:00 AM');
		expect(message?.action).toEqual({ label: 'Generate my paper', href: '/sources' });
	});

	it('still offers to generate when the next slot is missing or malformed', () => {
		const message = describeStatus(reason('edition_failed', { next_compose_at: 'nope' }), 'UTC');
		expect(message?.body).toBe('Something went wrong putting it together. You can generate one now.');
	});

	it('gives the catch-all with its reference', () => {
		const message = describeStatus(reason('unavailable', { ref: 'dead:42' }), 'UTC');
		expect(message?.headline).toBe("We can't print this paper right now");
		expect(message?.body).toMatch(/nothing you need to do/);
		expect(message?.body).toMatch(/Reference: dead:42\.$/);
	});

	it('gives the catch-all for a code this build does not know', () => {
		const message = describeStatus(reason('something_new', { ref: 'x:1' }), 'UTC');
		expect(message?.code).toBe('unavailable');
		expect(message?.body).not.toMatch(/Reference/);
	});
});

describe('describeNote', () => {
	it('says a catch-up edition was printed late, at its local time', () => {
		const note = { kind: 'edition_note', code: 'catchup', params: { composed_at: '2026-11-06T14:12:00+00:00' } };
		expect(describeNote(note, 'America/New_York')).toBe(
			'Late edition: printed at 9:12 AM, later than scheduled.'
		);
	});

	it('drops the time when it is missing', () => {
		expect(describeNote({ kind: 'edition_note', code: 'catchup', params: {} }, 'UTC')).toBe(
			'Late edition: printed later than scheduled.'
		);
	});

	it('ignores notes it does not know', () => {
		expect(describeNote({ kind: 'edition_note', code: 'other', params: {} }, 'UTC')).toBeNull();
	});
});
