import { describe, expect, it } from 'vitest';
import { ReadingController, type ReadingTransport } from './readingController.svelte';
import type { KeptMaterial } from '../api/notes';

const nothing = (): KeptMaterial => ({ marks: [], sources: [], aside: [] });

function mark(highlightId: string): KeptMaterial['marks'][number] {
	return { highlightId, itemVersionId: 'v1', blockIndex: 0, quote: 'a quote', colour: 'yellow', itemTitle: 'A story', itemUrl: null };
}

type Call = { kind: string; markId: string; settle: (value: boolean | KeptMaterial | null) => void };

/**
 * A transport whose answers the test releases by hand, so response order is a
 * decision rather than a race. This is the layer the old tests never had: the fold
 * was proven, the ordering was not.
 */
function scripted() {
	const calls: Call[] = [];
	const pending = <T>(kind: string, markId = ''): Promise<T> =>
		new Promise<T>((resolve) => calls.push({ kind, markId, settle: resolve as never }));

	const transport: ReadingTransport = {
		loadKept: (noteId) => pending<KeptMaterial | null>('loadKept', noteId),
		keepMark: (_noteId, highlightId) => pending<boolean>('keepMark', highlightId),
		unkeepMark: (_noteId, highlightId) => pending<boolean>('unkeepMark', highlightId),
		setAside: (_noteId, highlightId) => pending<boolean>('setAside', highlightId),
		clearAside: (_noteId, highlightId) => pending<boolean>('clearAside', highlightId)
	};
	return {
		transport,
		calls,
		/** Release the oldest unanswered call of a kind. */
		async answer(kind: string, value: boolean | KeptMaterial | null) {
			const index = calls.findIndex((call) => call.kind === kind);
			expect(index, `no pending ${kind} to answer`).toBeGreaterThanOrEqual(0);
			const [call] = calls.splice(index, 1);
			await settle(call, value);
		},
		kinds: () => calls.map((call) => call.kind)
	};
}

/** Let every resolved promise and its continuations run. */
const flush = async (): Promise<void> => {
	for (let i = 0; i < 8; i += 1) await Promise.resolve();
};

/** Answer one call, in whatever order the test chooses. */
const settle = async (call: Call, value: boolean | KeptMaterial | null): Promise<void> => {
	call.settle(value);
	await flush();
};

function rig() {
	const script = scripted();
	const controller = new ReadingController(script.transport, new Map<string, KeptMaterial>());
	return { controller, script };
}

describe('keeping reading: what the reader sees', () => {
	it('paints a pin before the server answers, and an unpin before it answers too', async () => {
		const { controller, script } = rig();
		controller.show('n1');
		await script.answer('loadKept', nothing());
		expect(controller.pinned).toEqual([]);

		controller.togglePin('m1');
		expect(controller.pinned).toEqual(['m1']);
		controller.togglePin('m1');
		expect(controller.pinned).toEqual([]);
		// One request at a time per mark: the second click coalesced into an intent.
		expect(script.kinds()).toEqual(['keepMark']);
	});

	/**
	 * The reported bug: pin, unpin, and the kept read taken before the unpin commits
	 * lands afterwards and puts the row back.
	 */
	it('stays unpinned when a read taken before the unpin lands after it', async () => {
		const { controller, script } = rig();
		controller.show('n1');
		await script.answer('loadKept', nothing());

		controller.togglePin('m1');
		controller.togglePin('m1');
		await script.answer('keepMark', true);
		await script.answer('unkeepMark', true);

		// Two refreshes are out: one issued after the keep, one after the unkeep.
		expect(script.kinds()).toEqual(['loadKept', 'loadKept']);
		await script.answer('loadKept', { ...nothing(), marks: [mark('m1')] });
		expect(controller.pinned).toEqual([]);
		await script.answer('loadKept', nothing());
		expect(controller.pinned).toEqual([]);
		expect(controller.kept?.marks).toEqual([]);
	});

	it('cannot be walked backwards by a read that lands out of order', async () => {
		const { controller, script } = rig();
		controller.show('n1');
		// Leave the first read unanswered, so two reads are out at once: the pin sends,
		// and its refresh queues behind the read the first paint already asked for.
		controller.togglePin('m1');
		await script.answer('keepMark', true);
		expect(script.kinds()).toEqual(['loadKept', 'loadKept']);
		const [older, newer] = script.calls;
		script.calls.length = 0;
		// The newer read answers first, and says nothing is pinned. The reader's intent
		// outlives that disagreement, so the fold still shows the pin.
		await settle(newer, nothing());
		expect(controller.kept?.marks).toEqual([]);
		expect(controller.pinned).toEqual(['m1']);
		// The older read lands last and describes the pinned state. `kept` must not move:
		// the reader's last word and the newest read are the only two owners of it.
		await settle(older, { ...nothing(), marks: [mark('m1')] });
		expect(controller.kept?.marks).toEqual([]);
		expect(controller.pinned).toEqual(['m1']);
	});

	it('keeps the last reading on screen while it reconciles, so a pin does not flash', async () => {
		const { controller, script } = rig();
		controller.show('n1');
		await script.answer('loadKept', nothing());
		controller.togglePin('m1');
		await script.answer('keepMark', true);
		// A read is out and unanswered: the margin keeps what it had.
		expect(controller.kept).not.toBeNull();
		expect(controller.loading).toBe(false);
	});

	it('drops an intent the server refuses, so the reader sees the truth', async () => {
		const { controller, script } = rig();
		controller.show('n1');
		await script.answer('loadKept', nothing());
		controller.togglePin('m1');
		expect(controller.pinned).toEqual(['m1']);
		await script.answer('keepMark', false);
		expect(controller.pinned).toEqual([]);
	});

	it('applies the same rule to set-aside', async () => {
		const { controller, script } = rig();
		controller.show('n1');
		await script.answer('loadKept', nothing());
		controller.toggleAside('m1');
		expect(controller.setAside).toEqual(['m1']);
		controller.toggleAside('m1');
		expect(controller.setAside).toEqual([]);
		await script.answer('setAside', true);
		await script.answer('clearAside', true);
		// A refresh still reporting the mark set aside must not re-add it.
		await script.answer('loadKept', { ...nothing(), aside: ['m1'] });
		expect(controller.setAside).toEqual([]);
		await script.answer('loadKept', nothing());
		expect(controller.setAside).toEqual([]);
	});

	it('drops intents and drops the old note\'s read when the reader opens another note', async () => {
		const { controller, script } = rig();
		controller.show('n1');
		// Both notes have a read out; the first one still says the mark is pinned.
		controller.togglePin('m1');
		controller.toggleAside('m1');
		controller.show('n2');
		expect(controller.pinned).toEqual([]);
		expect(controller.setAside).toEqual([]);
		await script.answer('loadKept', { ...nothing(), marks: [mark('m1')], aside: ['m1'] });
		expect(controller.pinned).toEqual([]);
		expect(controller.setAside).toEqual([]);
		await script.answer('loadKept', nothing());
		expect(controller.kept?.marks).toEqual([]);
	});

	it('never resurrects a mark from the cache when re-entering a note', async () => {
		const { controller, script } = rig();
		controller.show('n1');
		await script.answer('loadKept', nothing());
		controller.togglePin('m1');
		await script.answer('keepMark', true);
		await script.answer('loadKept', { ...nothing(), marks: [mark('m1')] });
		expect(controller.pinned).toEqual(['m1']);
		// Leaving and returning seeds from the cache, which still says pinned, then the
		// server corrects it. In between the reader must not see a stale intent.
		controller.show('n2');
		await script.answer('loadKept', nothing());
		controller.show('n1');
		// The cache still says pinned, so the first paint says pinned until the read lands.
		expect(controller.pinned).toEqual(['m1']);
		await script.answer('loadKept', nothing());
		expect(controller.pinned).toEqual([]);
	});
});
