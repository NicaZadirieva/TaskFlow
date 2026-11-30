import { render, screen } from '@testing-library/react';
import { beforeEach, expect, it, vi } from 'vitest';
import ChangePasswordPage from '@/app/(other_pages)/settings/change_password/page';
import getCurrentUserServerReq from '@/api/requests/user/get_current_user/server/get_current_user.req';
import getServerUsersReq from '@/api/requests/user/get_users/server/get_users.req';
import { TenantRole } from '@/api/types/user.types';

vi.mock('@/api/requests/user/get_current_user/server/get_current_user.req');
vi.mock('@/api/requests/user/get_users/server/get_users.req');
vi.mock('@/components/ui/settings', () => ({
	ChangePasswordTable: () => <p>Password table</p>
}));
beforeEach(() => vi.clearAllMocks());

it.each([TenantRole.CLIENT, TenantRole.TEAM])(
	'denies %s before loading users',
	async (role) => {
		vi.mocked(getCurrentUserServerReq).mockResolvedValue({
			user_id: 1,
			tenant_id: 1,
			tenant_slug: 'acme',
			role
		});
		render(await ChangePasswordPage());
		expect(screen.getByText('Доступ запрещён')).toBeVisible();
		expect(getServerUsersReq).not.toHaveBeenCalled();
	}
);

it.each([true, false])(
	'allows only an active OWNER (active=%s)',
	async (active) => {
		vi.mocked(getCurrentUserServerReq).mockResolvedValue({
			user_id: 1,
			tenant_id: 1,
			tenant_slug: 'acme',
			role: TenantRole.OWNER
		});
		vi.mocked(getServerUsersReq).mockResolvedValue({
			users: [{ id: 1, isActive: active }]
		} as Awaited<ReturnType<typeof getServerUsersReq>>);
		render(await ChangePasswordPage());
		expect(
			screen.getByText(active ? 'Password table' : 'Доступ запрещён')
		).toBeVisible();
	}
);
