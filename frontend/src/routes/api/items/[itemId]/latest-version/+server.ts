import { contentProxy } from '../../../../../lib/server/contentProxy';
import type { RequestHandler } from './$types';

export const GET: RequestHandler = (event) => contentProxy(event, `/v1/items/${encodeURIComponent(event.params.itemId)}/latest-version`);
