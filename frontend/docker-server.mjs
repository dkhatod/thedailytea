// adapter-node 6 derives the request origin from proxy headers. Set those
// headers from the operator's configured origin, never from the client.
const origin = new URL(process.env.ORIGIN ?? 'http://127.0.0.1:3000');
if (!['http:', 'https:'].includes(origin.protocol) || origin.origin !== origin.href.replace(/\/$/, '')) {
	throw new Error('ORIGIN must be an HTTP(S) origin without a path');
}
process.env.PROTOCOL_HEADER = 'x-dailytea-protocol';
process.env.HOST_HEADER = 'x-dailytea-host';

const { server } = await import('./build/index.js');
server.prependListener('request', (request) => {
	request.headers['x-dailytea-protocol'] = origin.protocol.slice(0, -1);
	request.headers['x-dailytea-host'] = origin.host;
});
