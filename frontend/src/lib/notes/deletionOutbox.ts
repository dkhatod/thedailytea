/** A separate key per note avoids lost updates when multiple tabs enqueue deletes. */
export class DeletionOutbox {
	private readonly prefix: string;

	constructor(private readonly storage: Storage, readonly userId: string) {
		if (!userId) throw new Error('Account identity is required');
		this.prefix = `dailytea.note-delete.v1:${encodeURIComponent(userId)}:`;
	}

	add(id: string): void {
		this.storage.setItem(this.prefix + encodeURIComponent(id), '1');
	}

	remove(id: string): void {
		this.storage.removeItem(this.prefix + encodeURIComponent(id));
	}

	list(): string[] {
		const ids: string[] = [];
		for (let index = 0; index < this.storage.length; index += 1) {
			const key = this.storage.key(index);
			if (!key?.startsWith(this.prefix)) continue;
			try {
				ids.push(decodeURIComponent(key.slice(this.prefix.length)));
			} catch {
				// Ignore malformed keys; do not delete anything on their behalf.
			}
		}
		return ids;
	}
}
