<script lang="ts">
	import { formatClock, formatLongDate, formatWeekday } from './format';

	interface Props {
		paperName: string;
		number: number;
		localDate: string;
		composedAt: string;
		timezone: string;
		stories: number;
		sources: number;
		sections: number;
	}

	let {
		paperName,
		number,
		localDate,
		composedAt,
		timezone,
		stories,
		sources,
		sections
	}: Props = $props();

	const EAR =
		'hidden w-40 shrink-0 border border-(--rule-strong) p-2 text-center min-[900px]:block';
</script>

<header>
	<div class="flex items-stretch justify-between gap-4 pb-3">
		<div class={EAR}>
			<p class="font-label text-[0.62rem] tracking-[0.12em] uppercase">
				{formatWeekday(localDate)} edition
			</p>
			<p class="font-headline mt-1 text-xl leading-none font-bold">No. {number}</p>
			<p class="mt-1 text-[0.7rem] text-(--muted) italic">Composed for you</p>
		</div>

		<h1
			class="font-masthead flex-1 self-center text-center text-[2.75rem] leading-none sm:text-6xl lg:text-[5.5rem]"
		>
			{paperName}
		</h1>

		<div class={EAR}>
			<p class="font-headline text-xl leading-none font-bold">
				{stories}
				{stories === 1 ? 'story' : 'stories'}
			</p>
			<p class="font-label mt-1.5 text-[0.62rem] tracking-[0.12em] uppercase">
				from {sources}
				{sources === 1 ? 'source' : 'sources'}
			</p>
			<p class="mt-1 text-[0.7rem] text-(--muted) italic">
				Updated {formatClock(composedAt, timezone)}{timezone === 'UTC' ? ' UTC' : ''}
			</p>
		</div>
	</div>

	<div
		class="font-label grid grid-cols-1 gap-1 border-y-[3px] border-double border-(--rule-strong) py-1.5 text-center text-[0.68rem] tracking-[0.1em] uppercase min-[720px]:grid-cols-3"
	>
		<p class="min-[720px]:text-left">
			<time datetime={localDate}>{formatLongDate(localDate)}</time>
		</p>
		<p class="hidden text-(--muted) normal-case italic min-[720px]:block">
			All the news you chose, and nothing you didn't.
		</p>
		<p class="min-[720px]:text-right">
			Section {sections} · Issue No. {number}
		</p>
	</div>
</header>
