export async function prepareAvatar(file: File): Promise<Blob> {
	const image = await createImageBitmap(file);
	try {
		const scale = Math.min(1, 1024 / image.width, 1024 / image.height);
		const canvas = document.createElement('canvas');
		canvas.width = Math.max(1, Math.round(image.width * scale));
		canvas.height = Math.max(1, Math.round(image.height * scale));
		const context = canvas.getContext('2d');
		if (!context) throw new Error();
		context.drawImage(image, 0, 0, canvas.width, canvas.height);
		const { promise, resolve, reject } = Promise.withResolvers<Blob>();
		canvas.toBlob((value) => value ? resolve(value) : reject(), 'image/png');
		const blob = await promise;
		if (blob.size > 2 * 1024 * 1024) throw new Error();
		return blob;
	} finally {
		image.close();
	}
}
