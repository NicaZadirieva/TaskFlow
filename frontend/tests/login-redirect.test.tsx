import { beforeEach, expect, it, vi } from 'vitest';
import { cookies } from 'next/headers';
import { redirect } from 'next/navigation';
import { logInReq } from '@/api/requests';
import getCurrentUserServerReq from '@/api/requests/user/get_current_user/server/get_current_user.req';
import { TenantRole } from '@/api/types/user.types';
import RequestError from '@/api/utils/error';
import { loginAction, logoutAction } from '@/app/login/api/actions';
import { parseFilters } from '@/lib/taskFiltersUrl';

vi.mock('next/headers');
vi.mock('next/navigation', () => ({ redirect: vi.fn() }));
vi.mock('@/api/requests', () => ({ logInReq: vi.fn() }));
vi.mock('@/api/requests/user/get_current_user/server/get_current_user.req');

const setCookie = vi.fn();
const deleteCookie = vi.fn();

beforeEach(() => {
	vi.mocked(cookies).mockResolvedValue({ set: setCookie, delete: deleteCookie } as unknown as Awaited<ReturnType<typeof cookies>>);
	vi.mocked(logInReq).mockResolvedValue('session-token');
});

it('deletes the session before redirecting to login on logout', async () => {
	vi.mocked(redirect).mockImplementation(() => {
		expect(deleteCookie).toHaveBeenCalledWith('jwt');
		throw new Error('redirect');
	});
	await expect(logoutAction()).rejects.toThrow('redirect');
	expect(redirect).toHaveBeenCalledWith('/login');
});

it.each([
	[TenantRole.OWNER, '/'],
	[TenantRole.CLIENT, '/projects'],
	[TenantRole.TEAM, '/tasks?user=42']
])('returns the landing page for %s after establishing the session', async (role, redirectTo) => {
	vi.mocked(getCurrentUserServerReq).mockImplementation(async () => {
		expect(setCookie).toHaveBeenCalledWith(expect.objectContaining({ name: 'jwt', value: 'session-token', httpOnly: true }));
		return { role, user_id: 42, tenant_id: 7, tenant_slug: 'acme' };
	});
	const result = await loginAction('user@example.com', 'password');
	expect(result).toEqual({ success: true, redirectTo });
	if (role === TenantRole.TEAM) {
		expect(parseFilters(new URL(redirectTo, 'https://app.example').searchParams).user_ids).toEqual([42]);
	}
});

it('does not resolve a landing page when credentials are rejected', async () => {
	vi.mocked(logInReq).mockRejectedValue(new RequestError('Invalid credentials', 401));
	const result = await loginAction('user@example.com', 'wrong-password');
	expect(result).toEqual({ error: 'Invalid credentials', status: 401 });
	expect(getCurrentUserServerReq).not.toHaveBeenCalled();
	expect(setCookie).not.toHaveBeenCalled();
});

it('returns tenant choices without establishing a session', async () => {
	const tenants = [{ tenant_id: 7, name: 'Acme', slug: 'acme' }, { tenant_id: 8, name: 'Other', slug: 'other' }];
	vi.mocked(logInReq).mockResolvedValue({ tenants });
	expect(await loginAction('user@example.com', 'password')).toEqual({ tenants });
	expect(setCookie).not.toHaveBeenCalled();
	expect(getCurrentUserServerReq).not.toHaveBeenCalled();
});

it('passes the selected tenant to credential verification', async () => {
	vi.mocked(getCurrentUserServerReq).mockResolvedValue({ role: TenantRole.TEAM, user_id: 42, tenant_id: 8, tenant_slug: 'other' });
	expect(await loginAction('user@example.com', 'password', 8)).toEqual({ success: true, redirectTo: '/tasks?user=42' });
	expect(logInReq).toHaveBeenCalledWith('user@example.com', 'password', 8);
});

it('returns an error without a redirect when the current user cannot be loaded', async () => {
	vi.mocked(getCurrentUserServerReq).mockRejectedValue(new RequestError('Unavailable', 503));
	expect(await loginAction('user@example.com', 'password')).toEqual({ error: 'Unavailable', status: 503 });
});
