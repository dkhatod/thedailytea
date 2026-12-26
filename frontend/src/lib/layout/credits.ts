export interface Credit {
  text: string;
  url?: string | null;
}

const MAX_TEXT = 200;
const MAX_URL = 500;

export function safeCreditUrl(value: unknown): string | null {
  if (typeof value !== 'string') return null;
  const text = value.trim();
  if (!text || text.length > MAX_URL || /[\s\u0000-\u001f\u007f]/.test(text)) return null;
  let parsed: URL;
  try {
    parsed = new URL(text);
  } catch {
    return null;
  }
  if (parsed.protocol !== 'http:' && parsed.protocol !== 'https:') return null;
  if (!parsed.hostname || parsed.username || parsed.password) return null;
  return text;
}

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === 'object' && value !== null && !Array.isArray(value);
}

export function creditFrom(raw: unknown): Credit | null {
  if (!isRecord(raw)) return null;
  const text = typeof raw.text === 'string' ? raw.text.trim() : '';
  if (!text || text.length > MAX_TEXT || /[\u0000-\u001f\u007f]/.test(text)) return null;
  return { text, url: safeCreditUrl(raw.url) };
}

export function uniqueCredits(credits: readonly Credit[]): Credit[] {
  const seen = new Set<string>();
  const out: Credit[] = [];
  for (const credit of credits) {
    const text = typeof credit.text === 'string' ? credit.text.trim() : '';
    if (!text || text.length > MAX_TEXT || /[\u0000-\u001f\u007f]/.test(text)) continue;
    const url = safeCreditUrl(credit.url);
    const key = `${text}\u0000${url ?? ''}`;
    if (seen.has(key)) continue;
    seen.add(key);
    out.push({ text, url });
  }
  return out;
}

export function creditsFromFrozenSources(frozen: Record<string, unknown>): Credit[] {
  const found: Credit[] = [];
  for (const entry of Object.values(frozen)) {
    if (!isRecord(entry)) continue;
    const credit = creditFrom(entry.credit);
    if (credit) found.push(credit);
  }
  return uniqueCredits(found);
}

export function itemCreditFrom(
  frozen: Record<string, unknown>,
  reasons: readonly { code?: string; params?: Record<string, unknown> }[]
): Credit | null {
  const matched = reasons.find((reason) => reason.code === 'matched_feed');
  const alias = matched?.params?.alias;
  if (typeof alias !== 'string' || !alias) return null;
  const source = frozen[alias];
  if (!isRecord(source)) return null;
  return creditFrom(source.credit);
}
