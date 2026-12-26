import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { beforeEach, expect, it, vi } from 'vitest';
import ProjectOvertimeRuleEditor from '@/components/ui/project/widgets/ProjectOvertimeRuleEditor';
import getProjectOvertimeRule from '@/api/requests/project/get_overtime_rule/client/req';
import saveProjectOvertimeRule from '@/api/requests/project/save_overtime_rule/client/req';
import getClientUsersReq from '@/api/requests/user/get_users/client/get_users.req';
import { TenantRole } from '@/entities/user.interface';

vi.mock('@/api/requests/project/get_overtime_rule/client/req');
vi.mock('@/api/requests/project/save_overtime_rule/client/req');
vi.mock('@/api/requests/user/get_users/client/get_users.req');

beforeEach(() => {
	vi.mocked(getClientUsersReq).mockResolvedValue({
		users: [
			{
				id: 4,
				name: 'Иван Специалист',
				login: 'ivan',
				email: 'ivan@example.test',
				role: TenantRole.TEAM,
				isActive: true
			},
			{
				id: 2,
				name: 'Клиент',
				login: 'client',
				email: 'client@example.test',
				role: TenantRole.CLIENT,
				isActive: true
			}
		]
	});
});

it('adds individual coefficients for a selected specialist', async () => {
	vi.mocked(getProjectOvertimeRule).mockResolvedValue(null);
	vi.mocked(saveProjectOvertimeRule).mockResolvedValue(undefined);
	const client = new QueryClient();
	const user = userEvent.setup();
	render(
		<QueryClientProvider client={client}>
			<ProjectOvertimeRuleEditor projectId={42} />
		</QueryClientProvider>
	);
	expect(
		await screen.findByText(
			'Правило не задано: переработка оплачивается по базовой ставке назначения без коэффициентов.'
		)
	).toBeVisible();
	await user.click(
		screen.getByRole('button', { name: 'Добавить специалиста' })
	);
	await user.click(screen.getByRole('combobox', { name: 'Специалист 1' }));
	await user.click(
		screen.getByText('Иван Специалист', {
			selector: '.ant-select-item-option-content'
		})
	);
	fireEvent.change(screen.getByLabelText('Порог специалиста 1, ч'), {
		target: { value: '2' }
	});
	fireEvent.change(
		screen.getByLabelText('Коэффициент за первые часы специалиста 1'),
		{ target: { value: '1.5' } }
	);
	fireEvent.change(
		screen.getByLabelText('Коэффициент за последующие часы специалиста 1'),
		{ target: { value: '2' } }
	);
	await user.click(
		screen.getByRole('combobox', { name: 'Порядок применения специалиста 1' })
	);
	await user.click(
		screen.getByText('Порог накапливается за задачу', {
			selector: '.ant-select-item-option-content'
		})
	);
	await user.click(screen.getByRole('button', { name: 'Сохранить правило' }));
	await waitFor(() =>
		expect(saveProjectOvertimeRule).toHaveBeenLastCalledWith(42, {
			specialists: [
				{
					user_id: 4,
					threshold_hours: 2,
					first_hours_coefficient: 1.5,
					subsequent_hours_coefficient: 2,
					application_order: 'cumulative'
				}
			]
		})
	);
	expect(
		await screen.findByText(
			'Сохранено: Иван Специалист: порог 2 ч, коэффициент за первые часы ×1.5, за последующие ×2; порог накапливается за задачу.'
		)
	).toBeVisible();
	client.clear();
}, 15_000);

it('shows saved specialist rules and clears them when removed', async () => {
	vi.mocked(getProjectOvertimeRule).mockResolvedValue({
		specialists: [
			{
				user_id: 4,
				threshold_hours: 3,
				first_hours_coefficient: 1.25,
				subsequent_hours_coefficient: 1.75,
				application_order: 'daily'
			}
		]
	});
	vi.mocked(saveProjectOvertimeRule).mockResolvedValue(undefined);
	const client = new QueryClient();
	const user = userEvent.setup();
	render(
		<QueryClientProvider client={client}>
			<ProjectOvertimeRuleEditor projectId={42} />
		</QueryClientProvider>
	);
	expect(
		await screen.findByText(
			'Сохранено: Иван Специалист: порог 3 ч, коэффициент за первые часы ×1.25, за последующие ×1.75; порог сбрасывается каждый местный день.'
		)
	).toBeVisible();
	expect(screen.getByLabelText('Порог специалиста 1, ч')).toHaveValue('3.00');
	await user.click(
		screen.getByRole('button', { name: 'Удалить правило специалиста 1' })
	);
	await user.click(screen.getByRole('button', { name: 'Сохранить правило' }));
	await waitFor(() =>
		expect(saveProjectOvertimeRule).toHaveBeenLastCalledWith(42, {
			specialists: []
		})
	);
	expect(
		await screen.findByText(
			'Правило не задано: переработка оплачивается по базовой ставке назначения без коэффициентов.'
		)
	).toBeVisible();
	client.clear();
}, 15_000);
