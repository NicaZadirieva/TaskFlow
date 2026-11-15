/** Returns the browser API proxy or the direct backend URL for server requests. */
export default function getBackendUrl() {
	if (typeof window !== 'undefined') {
		return '/api/backend';
	}

	return process.env.NEXT_PUBLIC_BACKEND_URL;
}
