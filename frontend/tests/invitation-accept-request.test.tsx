import { afterEach, expect, it, vi } from 'vitest';
import acceptInvitation from '@/api/requests/invitation/accept/client/req';
import InvitationAcceptanceError from '@/api/requests/invitation/accept/error';

vi.mock('@/utils/isMockEnabled', () => ({ default: () => false }));
vi.mock('@/utils/getBackendUrl', () => ({ default: () => '/api/backend' }));

afterEach(() => vi.unstubAllGlobals());

it('accepts only 204 and sends invitation credentials without cookies or referrer', async () => {
	const fetchMock = vi.fn().mockResolvedValue({ status: 204 });
	vi.stubGlobal('fetch', fetchMock);
	const dto = {
		token: 'test-token',
		name: 'Анна',
		password: 'strong-password'
	};
	await expect(acceptInvitation(dto)).resolves.toBeUndefined();
	expect(fetchMock).toHaveBeenCalledWith(
		'/api/backend/invitation/accept',
		expect.objectContaining({
			method: 'POST',
			credentials: 'omit',
			referrerPolicy: 'no-referrer',
			redirect: 'error',
			headers: { 'Content-Type': 'application/json' },
			body: JSON.stringify(dto),
			signal: expect.any(AbortSignal)
		})
	);
});

it.each([200, 400, 404, 409, 410, 422, 500])(
	'retains HTTP %s for the form without exposing backend details',
	async (status) => {
		vi.stubGlobal('fetch', vi.fn().mockResolvedValue({ status }));
		const request = acceptInvitation({
			token: 'test-token',
			name: 'Анна',
			password: 'strong-password'
		});
		await expect(request).rejects.toBeInstanceOf(InvitationAcceptanceError);
		await expect(request).rejects.toMatchObject({ status });
	}
);
