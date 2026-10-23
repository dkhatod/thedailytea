import type { HTMLInputAttributes } from 'svelte/elements';
/** Attributes shared by the native fallback and Bits button controls. */
export type ControlAttributes = {
 [K in 'id' | 'name' | 'form' | 'disabled' | 'required' | 'class' | 'title' | 'tabindex' | 'aria-label' | 'aria-labelledby' | 'aria-describedby' | 'aria-invalid']?: NonNullable<HTMLInputAttributes[K]>;
};
