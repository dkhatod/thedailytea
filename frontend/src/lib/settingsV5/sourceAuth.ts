import { formFields } from '../settings/schemaForm';
import type { PluginOut } from '../paper/types';

export type SourceAuthKind = 'none' | 'optional_key' | 'required_key' | 'account_login';

export interface SourceAuthField {
	name: string;
	label: string;
	description?: string;
	required: boolean;
}

export interface SourceAuthInfo {
	kind: SourceAuthKind;
	fields: SourceAuthField[];
	provider: string | null;
	providerLabel: string | null;
}

export function authOf(plugin: PluginOut | null | undefined): SourceAuthInfo {
	if (!plugin) return { kind: 'none', fields: [], provider: null, providerLabel: null };
	if (plugin.auth_provider) {
		return {
			kind: 'account_login',
			fields: [],
			provider: plugin.auth_provider,
			providerLabel: plugin.name || plugin.auth_provider
		};
	}
	const fields = formFields(plugin.config_schema)
		.filter((field) => field.kind === 'secret')
		.map((field) => ({
			name: field.name,
			label: field.label,
			description: field.description,
			required: field.required
		}));
	if (!fields.length) return { kind: 'none', fields: [], provider: null, providerLabel: null };
	return {
		kind: fields.some((field) => field.required) ? 'required_key' : 'optional_key',
		fields,
		provider: null,
		providerLabel: plugin.name || plugin.id
	};
}

export function authLabel(auth: SourceAuthInfo): string {
	if (auth.kind === 'optional_key') return 'Optional key';
	if (auth.kind === 'required_key') return 'Required key';
	if (auth.kind === 'account_login') return 'Account login';
	return 'No login';
}

export function keyTriggerLabel(auth: SourceAuthInfo, pluginName: string): string {
	if (auth.kind === 'required_key') return 'Required key for ' + pluginName;
	if (auth.kind === 'optional_key') return 'Optional key for ' + pluginName;
	return 'Account login for ' + pluginName;
}
