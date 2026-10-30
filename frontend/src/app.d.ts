// See https://svelte.dev/docs/kit/types#app.d.ts
// for information about these interfaces
declare global {
	namespace App {
		// interface Error {}
		// interface Locals {}
		// interface PageData {}
		interface PageState {
			sourceSettings?: import('./lib/settings/schemaForm').SourceSettings;
			/** Set only by the in-place open; its close steps back instead of replacing. */
			inPlace?: boolean;
		}
		// interface Platform {}
	}
}

export {};
