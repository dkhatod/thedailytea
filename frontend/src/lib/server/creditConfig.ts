export interface CreditConfig {
	display: 'show' | 'hide';
	placement: 'all' | 'footer';
}

const TRUE_TOKENS = ['1', 'true', 't', 'yes', 'y', 'on'];

export function readCreditConfig(): CreditConfig {
	const rawDisplay = (process.env.CREDIT_DISPLAY ?? '').trim().toLowerCase();
	const ack = (process.env.CREDIT_OPTOUT_ACKNOWLEDGED ?? '').trim().toLowerCase();
	const display =
		rawDisplay === 'hide' && TRUE_TOKENS.includes(ack) ? 'hide' : 'show';
	const rawPlacement = (process.env.CREDIT_PLACEMENT ?? '').trim().toLowerCase();
	const placement = rawPlacement === 'footer' ? 'footer' : 'all';
	return { display, placement };
}
