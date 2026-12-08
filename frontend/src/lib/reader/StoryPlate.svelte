<script lang="ts">
	import Media from '../renderers/Media.svelte';

	/**
	 * The picture that opens a story, drawn in the box the plan charged for it.
	 *
	 * A plate is not a body picture: it spans the story, and a fixed ratio drew a portrait
	 * (1456x1929) in a 657 x 370 box, so 84% of the box was white and the photograph read as a
	 * stamp. The plan states the box it charged, derived from the picture's own aspect, so the
	 * plate draws that box: a portrait gets a portrait box, a wide picture a wide one, and
	 * `contain` keeps the whole photograph — the box is made to suit the image, never the image
	 * cropped to the box (2026-11-11 review, third finding). An edition that states no box keeps
	 * the role's ratio and its reserved rows, which is all a pre-contract edition has.
	 */
	interface Props {
		url: string | undefined;
		alt?: string;
		/** The box the plan charged, in page px. */
		box?: { width: number; height: number };
		/** The role's ratio, for an edition that states no box. */
		ratio: string;
		/** The frozen plate aspect: a contract edition crops to it. */
		aspectRatio: string | null;
	}

	let { url, alt = '', box, ratio, aspectRatio }: Props = $props();
</script>

<figure
	class="mx-auto mt-2 mb-2 max-w-full"
	style:width={box ? `${box.width}px` : null}
	style:height={box ? `${box.height}px` : null}
>
	<Media
		image={{ url, alt }}
		ratio={box ? '' : ratio}
		{aspectRatio}
		fill={!!box}
		fit={aspectRatio ? 'cover' : 'contain'}
	/>
</figure>
