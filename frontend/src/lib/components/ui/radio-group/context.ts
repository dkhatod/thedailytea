import { createContext } from 'svelte';
export const [getRadioContext, setRadioContext] = createContext<{
 readonly enhanced: boolean; readonly value: string; readonly name: string | undefined;
 readonly disabled: boolean; readonly required: boolean;
 change(value: string): void;
 register(value: string, callback: () => void): () => void;
}>();
