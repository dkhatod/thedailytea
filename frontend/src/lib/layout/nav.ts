export const navLinks = [
	{ href: '/home', label: 'Home', path: '/home' },
	{ href: '/sources', label: 'My Sources', path: '/sources' },
	{ href: '/archive', label: 'Archive', path: '/archive' },
	{ href: '/extensions', label: 'Extensions', path: '/extensions' },
	{ href: '/profile', label: 'Profile', path: '/profile' }
] as const;

export type NavLink = (typeof navLinks)[number];

export function isCurrent(pathname: string, link: NavLink): boolean {
	return (
		pathname === link.path ||
		(link.path === '/sources' && /^\/papers\/[^/]+\/sources$/.test(pathname))
	);
}
