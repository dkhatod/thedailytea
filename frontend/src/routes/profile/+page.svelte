<script lang="ts">
	import { enhance } from '$app/forms';
	import type { SubmitFunction } from '$app/forms';
	import type { PageProps } from './$types';
	let { data, form }: PageProps = $props();
	let uploadError = $state('');
	let uploading = $state(false);
	let avatarVersion = $state(0);
	const convertAvatar: SubmitFunction = async ({ formData, cancel }) => {
		uploadError = '';
		const file = formData.get('avatar');
		if (!(file instanceof File) || !file.size) { uploadError = 'Choose an image first.'; cancel(); return; }
		if (!['image/png', 'image/jpeg', 'image/webp'].includes(file.type) || file.size > 20 * 1024 * 1024) {
			uploadError = 'Choose a PNG, JPEG or WebP image smaller than 20 MiB.'; cancel(); return;
		}
		uploading = true;
		try {
			const image = await createImageBitmap(file);
			try {
				const scale = Math.min(1, 1024 / image.width, 1024 / image.height);
				const canvas = document.createElement('canvas');
				canvas.width = Math.max(1, Math.round(image.width * scale));
				canvas.height = Math.max(1, Math.round(image.height * scale));
				const context = canvas.getContext('2d');
				if (!context) throw new Error();
				context.drawImage(image, 0, 0, canvas.width, canvas.height);
				const blob = await new Promise<Blob>((resolve, reject) => canvas.toBlob((value) => value ? resolve(value) : reject(), 'image/png'));
				if (blob.size > 2 * 1024 * 1024) throw new Error();
				formData.set('avatar', blob, 'avatar.png');
			} finally { image.close(); }
		} catch {
			uploadError = 'This image could not be prepared. Try a smaller PNG, no larger than 1024 × 1024 pixels.';
			uploading = false; cancel(); return;
		}
		return async ({ update }) => {
			try { await update(); avatarVersion += 1; } finally { uploading = false; }
		};
	};
</script>

<svelte:head><title>Profile — The Daily Tea</title><meta name="description" content="Manage your Daily Tea account, profile picture and password." /></svelte:head>

<div class="profile-desk">
	<main>
		<header>
			<a class="masthead" href="/home">The Daily Tea</a>
			<nav aria-label="Main navigation"><a href="/home">Home</a><a href="/archive">Archive</a><a href="/profile" aria-current="page">Profile</a><a href="/sources">Sources</a></nav>
		</header>
		<p class="eyebrow">The subscriber’s desk</p>
		<h1>Your profile</h1>
		<p class="intro">A few personal details. A paper that feels like yours.</p>
		{#if form?.message}<p class="notice" role="alert">{form.message}</p>{/if}
		{#if form?.success}<p class="notice" role="status">{form.success}</p>{/if}
		<section aria-labelledby="picture-heading">
			<div><p class="eyebrow">01 / Identity</p><h2 id="picture-heading">Profile picture</h2><p>A familiar face beside your name.</p></div>
			<div>
				{#if data.account.avatar_url}<img class="avatar" src={`${data.account.avatar_url}?v=${avatarVersion}`} alt="Your avatar" width="112" height="112" />{:else}<div class="initial" aria-label="No profile picture">{data.account.username.slice(0, 1).toUpperCase()}</div>{/if}
				<form method="POST" action="?/avatar" enctype="multipart/form-data" use:enhance={convertAvatar}>
					<label for="avatar">Upload or replace picture</label><input id="avatar" name="avatar" type="file" accept="image/png,image/jpeg,image/webp" required aria-describedby="avatar-help" />
					<p id="avatar-help" class="hint">PNG, JPEG or WebP. Images are resized and converted to PNG in your browser. Stored PNG: up to 1024 × 1024 pixels and 2 MiB.</p>
					<noscript><p class="hint">Without JavaScript, choose a non-interlaced, 8-bit RGB or RGBA PNG within those limits.</p></noscript>
					{#if uploadError}<p role="alert">{uploadError}</p>{/if}
					<button disabled={uploading}>{uploading ? 'Preparing & uploading…' : 'Save picture'}</button>
				</form>
				{#if data.account.avatar_url}<form method="POST" action="?/removeAvatar" use:enhance><button class="quiet">Remove picture</button></form>{/if}
			</div>
		</section>
		<section aria-labelledby="details-heading">
			<div><p class="eyebrow">02 / Account</p><h2 id="details-heading">Personal details</h2><p>Your timezone also sets the clock for your paper schedules.</p></div>
			<form method="POST" action="?/account" use:enhance>
				<label for="username">Username</label><input id="username" name="username" autocomplete="username" required maxlength="256" value={form?.values?.username ?? data.account.username} />
				<label for="timezone">Timezone</label><input id="timezone" name="timezone" required maxlength="64" placeholder="Europe/London" value={form?.values?.timezone ?? data.account.timezone} aria-describedby="timezone-help" />
				<p id="timezone-help" class="hint">Use an IANA timezone, such as America/New_York or Europe/London.</p>
				<button>Save details</button>
			</form>
		</section>
		<section aria-labelledby="password-heading">
			<div><p class="eyebrow">03 / Security</p><h2 id="password-heading">Change password</h2><p>Changing your password signs out all other sessions. This session stays signed in.</p></div>
			<form method="POST" action="?/password" use:enhance>
				<label for="current-password">Current password</label><input id="current-password" name="current_password" type="password" autocomplete="current-password" required />
				<label for="new-password">New password</label><input id="new-password" name="new_password" type="password" autocomplete="new-password" minlength="12" maxlength="1024" required aria-describedby="password-help" />
				<p id="password-help" class="hint">12 to 1024 characters. No special-character rules.</p>
				<label for="confirm-password">Confirm new password</label><input id="confirm-password" name="confirm_password" type="password" autocomplete="new-password" minlength="12" maxlength="1024" required />
				<button>Change password</button>
			</form>
		</section>
		<footer><p>Finished at the subscriber’s desk?</p><form method="POST" action="?/logout"><button class="quiet">Log out</button></form></footer>
	</main>
</div>

<style>
	.profile-desk { min-height: 100vh; padding: 32px 16px; background: var(--desk); color: var(--ink); font-family: var(--font-body); }
	main { max-width: 1000px; margin: auto; padding: clamp(20px, 5vw, 56px); background: var(--paper); box-shadow: 0 12px 40px #0004; }
	header { text-align: center; }
	.masthead { font-family: var(--font-masthead); font-size: clamp(36px, 7vw, 64px); text-decoration: none; }
	a { color: inherit; }
	nav { display: flex; flex-wrap: wrap; justify-content: center; gap: 12px 28px; border-block: 1px solid var(--ink); padding: 12px; margin: 16px 0 36px; font-family: var(--font-label); font-size: 13px; }
	nav a[aria-current] { font-weight: 700; text-decoration-thickness: 2px; }
	.eyebrow { font-family: var(--font-label); font-size: 11px; text-transform: uppercase; letter-spacing: .16em; color: var(--muted); }
	h1 { font-size: clamp(36px, 6vw, 52px); line-height: 1.2; margin: 8px 0; }
	h2 { font-size: 25px; margin: 6px 0 12px; }
	.intro { margin-bottom: 32px; font-style: italic; }
	section { display: grid; grid-template-columns: 1fr 1.4fr; gap: 40px; border-top: 1px solid var(--rule); padding: 30px 0; }
	p { line-height: 1.6; }
	label { display: block; font-family: var(--font-label); font-size: 13px; font-weight: 600; margin: 16px 0 6px; }
	input { display: block; width: 100%; min-width: 0; box-sizing: border-box; border: 1px solid var(--rule); padding: 10px; background: #ffffff50; font-family: var(--font-label); font-size: 16px; }
	button { margin-top: 16px; padding: 10px 18px; border: 1px solid var(--ink); background: var(--ink); color: var(--paper); font-family: var(--font-label); font-size: 13px; cursor: pointer; }
	button:disabled { opacity: .6; cursor: wait; }
	.quiet { background: transparent; color: var(--ink); }
	.hint { font-size: 13px; color: var(--muted); margin-top: 8px; }
	.avatar, .initial { width: 112px; height: 112px; object-fit: cover; border: 1px solid var(--rule); }
	.initial { display: grid; place-items: center; font-size: 50px; background: var(--paper-2); }
	.notice { border-left: 3px solid var(--accent); padding: 12px 18px; background: var(--paper-2); }
	footer { border-top: 3px double var(--ink); padding-top: 20px; display: flex; align-items: center; justify-content: space-between; gap: 20px; }
	@media (max-width: 640px) { section { grid-template-columns: 1fr; gap: 12px; } }
</style>
