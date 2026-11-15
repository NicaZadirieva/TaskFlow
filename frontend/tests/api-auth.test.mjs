import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { createRequire } from 'node:module';
import path from 'node:path';
import { test } from 'node:test';
import vm from 'node:vm';
import ts from 'typescript';
import { NextRequest } from 'next/server.js';

const require = createRequire(import.meta.url);

function loadSource(relativePath, env = {}, browser = false) {
	const filename = path.join(import.meta.dirname, '..', relativePath);
	const { outputText } = ts.transpileModule(readFileSync(filename, 'utf8'), {
		compilerOptions: { module: ts.ModuleKind.CommonJS }
	});
	const moduleExports = {};
	const context = {
		exports: moduleExports,
		require,
		URL,
		process: { env }
	};
	if (browser) {
		context.window = {};
	}
	vm.runInNewContext(outputText, context, { filename });
	return moduleExports;
}

test('browser requests stay on the frontend host even with a different backend host', () => {
	const { default: getBackendUrl } = loadSource(
		'utils/getBackendUrl.ts',
		{ NEXT_PUBLIC_BACKEND_URL: 'https://backend.example/v1' },
		true
	);
	const requestUrl = new URL(`${getBackendUrl()}/user/current`, 'https://app.example');
	assert.equal(requestUrl.href, 'https://app.example/api/backend/user/current');
});

test('server requests use the direct backend URL', () => {
	const { default: getBackendUrl } = loadSource('utils/getBackendUrl.ts', {
		NEXT_PUBLIC_BACKEND_URL: 'https://backend.example/v1'
	});
	assert.equal(getBackendUrl(), 'https://backend.example/v1');
});

test('API rewrite retains the API version with or without a trailing slash', async () => {
	for (const backendUrl of ['https://backend.example/v1', 'https://backend.example/v1/']) {
		const { default: config } = loadSource('next.config.ts', {
			NEXT_PUBLIC_BACKEND_URL: backendUrl
		});
		const rewrites = await config.rewrites();
		assert.equal(rewrites.length, 1);
		assert.equal(rewrites[0].source, '/api/backend/:path*');
		assert.equal(rewrites[0].destination, 'https://backend.example/v1/:path*');
	}
});

test('mock mode can start without a configured backend', async () => {
	const { default: config } = loadSource('next.config.ts');
	assert.equal((await config.rewrites()).length, 0);
});

test('API requests reach backend authentication instead of a login redirect', () => {
	const { proxy } = loadSource('proxy.ts');
	for (const cookie of ['', 'jwt=valid-token', 'jwt=expired-token']) {
		const response = proxy(new NextRequest('https://app.example/api/backend/user/current', {
			headers: { cookie }
		}));
		assert.equal(response.headers.get('x-middleware-next'), '1');
		assert.equal(response.headers.get('location'), null);
	}
});

test('protected pages still redirect unauthenticated visitors', () => {
	const { proxy } = loadSource('proxy.ts');
	for (const pathname of ['/projects', '/api/backend-other']) {
		const response = proxy(new NextRequest(`https://app.example${pathname}`));
		assert.equal(response.status, 307);
		assert.equal(response.headers.get('location'), 'https://app.example/login');
	}
});
