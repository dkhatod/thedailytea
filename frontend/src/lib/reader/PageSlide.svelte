<script module lang="ts">
	import type { Camera, Pad } from './camera';
	import type { Axis, Direction } from './gestures';

	/**
	 * A directional turn in flight: the spread leaving and the spread arriving,
	 * each drawn at its own camera. (docs/reader-rebuild-design.md (Camera and
	 * movement)).
	 */
	export interface Slide {
		from: string[];
		to: string[];
		oldCamera: Camera;
		newCamera: Camera;
		axis: Axis;
		dir: Direction;
		/** Where the gesture left the paper; the slide leaves from there. */
		pull: Pad;
	}
</script>

<script lang="ts">
	/**
	 * The spread slide. Two worlds are drawn for its length — the one leaving and
	 * the one arriving — because a directional turn moves the paper the way the
	 * gesture moved, not the way the camera re-frames. The real world stays
	 * mounted but hidden underneath (`.world.is-sliding`), so the same sheets are
	 * on screen before and after without a rebuild at the seam.
	 *
	 * Both directions use one keyframe pair offset by `--leave-*`, so the
	 * incoming spread enters exactly as far as the outgoing one leaves.
	 */
	import type { DrawnPage } from '../layout/page';
	import type { Edition, PageBox } from '../layout/types';
	import type { SheetBox } from './desk';
	import SheetGallery from './SheetGallery.svelte';

	interface Props {
		slide: Slide;
		/** The whole desk; this component keeps only the sheets each face needs. */
		sheets: SheetBox[];
		pages: DrawnPage[];
		pageIndex: (key: string) => number;
		edition: Edition;
		grid: PageBox;
		sectionTitles: Map<string, string>;
		onFollow: (page: string) => void;
	}

	let { slide, sheets, pages, pageIndex, edition, grid, sectionTitles, onFollow }: Props =
		$props();

	/** The two faces, in DOM order: the spread leaving, then the one arriving. */
	const faces = $derived([
		{ phase: 'out', camera: slide.oldCamera, keys: slide.from },
		{ phase: 'in', camera: slide.newCamera, keys: slide.to }
	] as const);
</script>

{#each faces as face (face.phase)}
	<div
		class="page-slide"
		class:enter={face.phase === 'in'}
		data-axis={slide.axis}
		style:--leave-x={slide.axis === 'x' ? `${-slide.dir * 100}%` : '0%'}
		style:--leave-y={slide.axis === 'y' ? `${-slide.dir * 100}%` : '0%'}
		style:--start-x={slide.axis === 'x' ? `${slide.pull.x}px` : '0px'}
		style:--start-y={slide.axis === 'y' ? `${slide.pull.y}px` : '0px'}
		aria-hidden="true"
		inert
	>
		<div
			class="slide-world"
			style="transform: translate3d({face.camera.x}px, {face.camera.y}px, 0) scale({face.camera.s});"
		>
			<SheetGallery
				sheets={sheets.filter((sheet) => face.keys.includes(sheet.key))}
				{pages}
				{pageIndex}
				{edition}
				{grid}
				focus={false}
				activeKeys={[]}
				readyKeys={face.keys}
				labelVisible={false}
				targetKey={null}
				{sectionTitles}
				{onFollow}
			/>
		</div>
	</div>
{/each}

<style>
	.page-slide {
		position: absolute;
		inset: 0;
		pointer-events: none;
		animation: page-leave var(--motion-slide) var(--motion-ease) both;
	}
	.page-slide.enter {
		animation-name: page-enter;
	}
	.slide-world {
		position: absolute;
		transform-origin: 0 0;
	}
	@keyframes page-leave {
		from {
			transform: translate3d(var(--start-x, 0px), var(--start-y, 0px), 0);
		}
		to {
			transform: translate3d(var(--leave-x), var(--leave-y), 0);
		}
	}
	@keyframes page-enter {
		from {
			transform: translate3d(
				calc(-1 * var(--leave-x) + var(--start-x, 0px)),
				calc(-1 * var(--leave-y) + var(--start-y, 0px)),
				0
			);
		}
		to {
			transform: translate3d(0, 0, 0);
		}
	}
</style>
