import { render, screen } from '@testing-library/react';
import { expect, it, vi } from 'vitest';
import AddTaskPage from '@/app/(other_pages)/task/new/page';
import getCurrentUserServerReq from '@/api/requests/user/get_current_user/server/get_current_user.req';
import getAllGithubLabelsReq from '@/api/requests/github_label/server/get_all.req';
import getProjectsServerReq from '@/api/requests/project/get_projects/server/req';
import { TenantRole } from '@/api/types/user.types';

vi.mock('@/api/requests/user/get_current_user/server/get_current_user.req');
vi.mock('@/api/requests/github_label/server/get_all.req');
vi.mock('@/api/requests/project/get_projects/server/req');

it('explains creation restrictions before loading form data for a CLIENT', async () => {
	vi.mocked(getCurrentUserServerReq).mockResolvedValue({
		user_id: 1,
		tenant_id: 1,
		tenant_slug: 'acme',
		role: TenantRole.CLIENT
	});
	render(await AddTaskPage());
	expect(screen.getByText('Вы не можете создавать задачи')).toBeVisible();
	expect(screen.queryByRole('textbox')).not.toBeInTheDocument();
	expect(getAllGithubLabelsReq).not.toHaveBeenCalled();
	expect(getProjectsServerReq).not.toHaveBeenCalled();
});
