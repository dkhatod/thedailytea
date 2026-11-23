/**
 * "Forget what I opened" (ADR-0096 amendment 1 §4.2, §9).
 *
 * One `DELETE` for the whole reading: the API clears the opens, the depth and the passes of this
 * reader, and keeps the pieces they set aside. The session decides whose record is forgotten, and
 * the API's answer is passed through: this route invents no status.
 */
import { contentProxy } from '#lib/server/contentProxy.js';
import type { RequestHandler } from './$types';

export const DELETE: RequestHandler = (event) =>
	contentProxy(event, '/v1/reads', { method: 'DELETE' });
