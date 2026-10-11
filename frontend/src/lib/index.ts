// place files you want to import through the `#lib` alias in this folder.
/** Shared look for form controls: a visible border, and a stronger one on focus. */
export const inputClass =
	'w-full rounded border-2 border-neutral-500 bg-white px-3 py-2 text-base text-neutral-900 ' +
	'focus:border-neutral-900 focus:outline-2 focus:outline-offset-2 focus:outline-neutral-900 ' +
	'aria-invalid:border-red-600';

export const buttonClass =
	'w-full rounded bg-neutral-900 px-4 py-2.5 font-semibold text-white hover:bg-neutral-700 ' +
	'disabled:opacity-60';
