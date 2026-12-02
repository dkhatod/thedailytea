/**
 * How a configured plugin's setup card takes its identity (ADR-0037 follow-up).
 *
 * The *form* is schema-driven: `ConfigFieldRow` renders whatever the plugin's
 * `config.schema.json` declares, so a new options field needs no frontend code.
 * One thing a JSON Schema cannot express is the **affordance** for the identity
 * field: an allevents.in city is pasted as a link and parsed out of the path,
 * a feed address is a URL, a handle is a handle. That lives here, keyed by
 * plugin id, in one table.
 *
 * The identity *field* itself is not hardcoded: it is the schema's first
 * `readOnly` property (`identityField`), which is the same annotation the
 * settings card uses to lock it. A plugin that declares no read-only field
 * falls back to a plain slug over the whole input.
 */
import {
	anilistUserFromInput,
	cityFromInput,
	cityName,
	citySlug,
	googleNewsFromInput,
	googleNewsName,
	youtubeFromInput,
	youtubeName
} from '../paper/sources';
import { identityField, type JsonSchema } from './schemaForm';

export interface SetupInput {
	/** The config key the typed value becomes (the schema's identity field). */
	field: string;
	label: string;
	placeholder: string;
	help: string;
	/** The input's text into the stored identity value, or a typed reason. */
	parse: (value: string) => { value: string } | { error: string };
	/** The source's display name from the identity value. */
	name: (value: string) => string;
	/**
	 * What an add-check failure code means for this plugin, where the general
	 * message would mislead ("not a feed" for an AniList profile).
	 */
	messages?: Partial<Record<string, string>>;
}

/** Longest name the API takes (`AddPluginRequest.name`). */
const NAME_MAX = 100;

/** A plain slug: lowercase, one dash between words. The safe default. */
export function defaultParse(value: string): { value: string } | { error: string } {
	const slug = citySlug(value.replace(/^\/+/, ''));
	if (!slug) return { error: 'Type the value this source is for.' };
	if (slug.length > 63) return { error: 'That value is too long.' };
	return { value: slug };
}

const titleCase = (slug: string) =>
	slug
		.split('-')
		.filter(Boolean)
		.map((part) => part[0].toUpperCase() + part.slice(1))
		.join(' ')
		.slice(0, NAME_MAX);

/**
 * Per-plugin input affordances. A plugin that is absent still works: the card
 * falls back to the schema's identity field with a plain slug.
 */
const INPUTS: Record<string, Omit<SetupInput, 'field'>> = {
	all_events: {
		label: 'City',
		placeholder: 'https://allevents.in/blacksburg — or just blacksburg',
		help:
			'Open the city on allevents.in, copy the link, and paste it here. ' +
			'The city is the part after the slash.',
		parse: (value) => {
			const parsed = cityFromInput(value);
			return 'error' in parsed ? { error: parsed.error } : { value: parsed.city };
		},
		name: (value) => cityName(value)
	},
	anilist: {
		label: 'Your AniList profile',
		placeholder: 'https://anilist.co/user/yourname — or just yourname',
		help:
			'Paste the link to your AniList profile, or just type your username. The profile must be public: ' +
			'the paper reads your Watching list for new and upcoming episodes.',
		parse: (value) => {
			const parsed = anilistUserFromInput(value);
			return 'error' in parsed ? { error: parsed.error } : { value: parsed.username };
		},
		name: (value) => `AniList · ${value}`,
		messages: {
			unsupported_source:
				'That AniList profile could not be read. Check that it is public on AniList, then try again.',
			source_not_found: 'There is no AniList user with that name. Check the spelling.'
		}
	},
	youtube: {
		label: 'YouTube channel, playlist or video',
		placeholder: 'https://www.youtube.com/@name — or a playlist or video link',
		help:
			'Paste a link to the channel or playlist. A video link follows the channel that posted it. ' +
			'An API key is optional: once the source is added, put it in its Settings for video length, comments, tags and more.',
		parse: (value) => {
			const parsed = youtubeFromInput(value);
			return 'error' in parsed ? { error: parsed.error } : { value: parsed.url };
		},
		name: (value) => youtubeName(value),
		messages: {
			unsupported_source:
				'YouTube did not answer for that link. Check it, or try again in a while: YouTube’s public feed is sometimes down for hours.',
			source_not_found: 'YouTube says that channel, playlist or video does not exist or is private.',
			source_unreachable: 'YouTube did not answer. Try again in a while.'
		}
	},
	google_news: {
		label: 'Topic or search words',
		placeholder: 'Technology — or any words, like climate change',
		help:
			'Type a topic (World, U.S., Business, Technology, Entertainment, Sports, Science, Health), ' +
			'any words to search for, or paste a Google News topic or search link.',
		parse: (value) => {
			const parsed = googleNewsFromInput(value);
			return 'error' in parsed ? { error: parsed.error } : { value: parsed.feed };
		},
		name: (value) => googleNewsName(value),
		messages: {
			unsupported_source: 'Google News did not return headlines for that. Try other words.',
			source_not_found: 'Google News does not know that topic. Pick one from the list instead.'
		}
	}
};

/** The setup input for a plugin: its registered affordance, or the schema default. */
export function setupInputFor(plugin: { id: string; config_schema: JsonSchema }): SetupInput {
	const field = identityField(plugin.config_schema);
	const fieldName = field?.name ?? 'identity';
	const fallback: Omit<SetupInput, 'field'> = {
		label: field?.label ?? 'Value',
		placeholder: field?.description ?? '',
		help: field?.description ?? '',
		parse: defaultParse,
		name: (value) => titleCase(value) || value.slice(0, NAME_MAX)
	};
	return { field: fieldName, ...(INPUTS[plugin.id] ?? fallback) };
}
