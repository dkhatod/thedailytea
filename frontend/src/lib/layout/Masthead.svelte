<script lang="ts">
	import { formatLongDate } from './format';

	interface Props {
		paperName: string;
		number: number;
		localDate: string;
		/** The sheet this masthead sits on, e.g. "A1". */
		label: string;
		stories: number;
		sources: number;
	}

	let { paperName, number, localDate, label, stories, sources }: Props = $props();
</script>

<!-- A blackletter nameplate, a motto, then a dateline bar between rules. -->
<header>
	<h1
		class="font-masthead pb-1 text-center text-[2.6rem] leading-[1.05] min-[900px]:text-[3.4rem]"
	>
		{paperName}
	</h1>
	<p class="font-headline pb-2 text-center text-[13px] text-(--muted) italic">
		All the news you chose, and nothing you didn't.
	</p>

	<div class="h-[3px] bg-(--rule-strong)"></div>
	<div class="mt-[2px] h-px bg-(--rule-strong)"></div>
	<p
		class="font-label grid grid-cols-3 gap-2 py-1.5 text-[10px] tracking-[0.14em] uppercase"
	>
		<span><time datetime={localDate}>{formatLongDate(localDate)}</time></span>
		<span class="text-center">
			{stories}
			{stories === 1 ? 'story' : 'stories'} · {sources}
			{sources === 1 ? 'source' : 'sources'}
		</span>
		<span class="text-right">No. {number} · {label}</span>
	</p>
	<div class="h-px bg-(--rule-strong)"></div>
	<div class="mt-[2px] h-[3px] bg-(--rule-strong)"></div>
</header>
