export const CARD_COPY: Record<string, { label: string; genre: string; host: string; blurb: string }> = {
	all_events: {
		label: 'Local events',
		genre: 'Local events',
		host: 'allevents.in',
		blurb:
			'What is on in a city, from allevents.in. Pick the city when you add it — a pasted link or just the city name.'
	},
	anilist: {
		label: 'AniList',
		genre: 'Anime & manga',
		host: 'anilist.co',
		blurb:
			'New and upcoming episodes of the shows you are watching, and what is trending in anime and manga. Add your public AniList profile.'
	},
	youtube: {
		label: 'YouTube',
		genre: 'Video',
		host: 'youtube.com',
		blurb:
			'New videos from a channel or playlist. Works with no setup; an optional API key adds length, comments, tags and more.'
	},
	google_news: {
		label: 'Google News',
		genre: 'News',
		host: 'news.google.com',
		blurb:
			'Headlines from Google News for a topic, like Technology, or for anything you search for, with the outlets that covered each story.'
	},
	web_recipe: {
		label: 'Web recipe',
		genre: 'Any page',
		host: 'Your recipe box',
		blurb:
			'Follow a page that has no feed. Use a saved recipe, or write one that points at the list and the fields inside each story.'
	},
	spotify: {
		label: 'Spotify',
		genre: 'Music & podcasts',
		host: 'spotify.com',
		blurb:
			'New releases from the artists you follow and new episodes of the podcasts you have saved. Connect your Spotify account to add it.'
	}
};

/** New plugins still get a card named from their manifest. */
export function copyFor(plugin: { id: string; name: string }) {
	return CARD_COPY[plugin.id] ?? {
		label: plugin.name,
		genre: 'Source',
		host: plugin.id.replace(/_/g, '.'),
		blurb: 'Add this source and set its options.'
	};
}
