import type { FormPrimitiveMarks, Palette, ReaderPrimitive } from './page-plan';

function alpha(hex: string | null | undefined, share: number): string {
	if (!hex || !/^#[0-9a-f]{6}$/i.test(hex)) return `rgba(6, 12, 30, ${share})`;
	const channels = [1, 3, 5].map((at) => parseInt(hex.slice(at, at + 2), 16));
	return `rgba(${channels.join(', ')}, ${share})`;
}

export function featherMaskOf(
	primitive: ReaderPrimitive,
	marks: FormPrimitiveMarks | null | undefined
): string {
	const feather = Math.max(0, marks?.feather_px ?? 0);
	const at = Math.max(0, 100 - Math.round((feather / Math.max(1, primitive.h_px)) * 100));
	return `linear-gradient(to bottom, #000 0%, #000 ${at}%, transparent 100%)`;
}

export interface ScrimBox {
	top: string | undefined;
	width: string;
	height: string | undefined;
	left: string | undefined;
	right: string | undefined;
	bottom: string | undefined;
	background: string;
}

export function scrimStyleFor(
	primitive: ReaderPrimitive,
	palette: Palette,
	marks: FormPrimitiveMarks | null | undefined
): ScrimBox {
	const night = marks?.night ?? palette.stock;
	const side = marks?.scrim_side ?? 'left';
	const alongHeight = side === 'bottom' || side === 'top';
	const width = Math.min(marks?.scrim_px ?? 0, alongHeight ? primitive.h_px : primitive.w_px);
	const core = Math.min(marks?.scrim_core_px ?? 0, width);
	const corePct = width > 0 ? Math.round((core / width) * 100) : 0;
	if (side === 'top') {
		return {
			top: '0px',
			width: '100%',
			height: `${width}px`,
			left: '0px',
			right: undefined,
			bottom: undefined,
			background: `linear-gradient(to bottom, ${alpha(night, 0.94)} 0%, ${alpha(night, 0.94)} ${corePct}%, ${alpha(night, 0)} 100%)`
		};
	}
	if (side === 'bottom') {
		return {
			top: 'auto',
			width: '100%',
			height: `${width}px`,
			left: '0px',
			right: undefined,
			bottom: '0px',
			background: `linear-gradient(to top, ${alpha(night, 0.94)} 0%, ${alpha(night, 0.94)} ${corePct}%, ${alpha(night, 0)} 100%)`
		};
	}
	return {
		top: undefined,
		width: `${width}px`,
		height: undefined,
		left: side === 'right' ? undefined : '0px',
		right: side === 'right' ? '0px' : undefined,
		bottom: undefined,
		background:
			side === 'right'
				? `linear-gradient(to left, ${alpha(night, 0.94)} 0%, ${alpha(night, 0.94)} ${corePct}%, ${alpha(night, 0)} 100%)`
				: `linear-gradient(to right, ${alpha(night, 0.94)} 0%, ${alpha(night, 0.94)} ${corePct}%, ${alpha(night, 0)} 100%)`
	};
}
