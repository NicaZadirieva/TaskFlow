import type { NextConfig } from 'next';

const nextConfig: NextConfig = {
	async rewrites() {
		const backendUrl = process.env.NEXT_PUBLIC_BACKEND_URL;
		if (!backendUrl) {
			return [];
		}

		const destination = backendUrl.endsWith('/')
			? backendUrl.slice(0, -1)
			: backendUrl;

		return [
			{
				source: '/api/backend/:path*',
				destination: `${destination}/:path*`
			}
		];
	}
};

export default nextConfig;
