import { contentProxy } from '../../../../lib/server/contentProxy';
import type { RequestHandler } from './$types';

export const GET: RequestHandler = (event) => contentProxy(event, `/v1/item-versions/${encodeURIComponent(event.params.versionId)}`);
