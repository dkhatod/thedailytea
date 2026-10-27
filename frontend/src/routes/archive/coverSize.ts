export function coverSize(itemCount: unknown): {
	width: number;
	height: number;
} {
	if (
		typeof itemCount !== "number" ||
		!Number.isSafeInteger(itemCount) ||
		itemCount < 0
	) {
		return { width: 252, height: 390 };
	}
	if (itemCount < 5) return { width: 240, height: 360 };
	if (itemCount < 10) return { width: 252, height: 390 };
	if (itemCount < 20) return { width: 264, height: 420 };
	return { width: 276, height: 450 };
}
