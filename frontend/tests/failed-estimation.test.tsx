import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { beforeEach, expect, it, vi } from 'vitest';
import FailedEstimation from '@/components/ui/task/features/FailedEstimation/FailedEstimation';
import markEstimationFailed from '@/api/requests/task/mark_estimation_failed/client/req';
import { TenantRole } from '@/api/types/user.types';

vi.mock('@/api/requests/task/mark_estimation_failed/client/req');
vi.mock('next/navigation', () => ({ useRouter: () => ({ refresh: vi.fn() }) }));

function renderAction(role: TenantRole, failed = false) {
	return render(<QueryClientProvider client={new QueryClient()}>
		<FailedEstimation taskId={42} role={role} failed={failed} />
	</QueryClientProvider>);
}

beforeEach(() => {
	vi.mocked(markEstimationFailed).mockReset();
});

it.each([TenantRole.OWNER, TenantRole.TEAM])('persists and displays the marker for %s', async (role) => {
	vi.mocked(markEstimationFailed).mockResolvedValue();
	renderAction(role);
	await userEvent.click(screen.getByRole('button', { name: 'Неудачная оценка' }));
	expect(markEstimationFailed).toHaveBeenCalledWith(42);
	expect(await screen.findByText('Оценка неверна')).toBeInTheDocument();
	expect(screen.queryByRole('button')).not.toBeInTheDocument();
});

it('hides the action from clients', () => {
	renderAction(TenantRole.CLIENT);
	expect(screen.queryByRole('button')).not.toBeInTheDocument();
});

it('restores a persisted marker', () => {
	renderAction(TenantRole.OWNER, true);
	expect(screen.getByText('Оценка неверна')).toBeInTheDocument();
	expect(markEstimationFailed).not.toHaveBeenCalled();
});

it('retains the action when persistence fails', async () => {
	vi.mocked(markEstimationFailed).mockRejectedValue(new Error('Ошибка сохранения'));
	renderAction(TenantRole.TEAM);
	await userEvent.click(screen.getByRole('button', { name: 'Неудачная оценка' }));
	await waitFor(() => expect(screen.getByRole('button', { name: 'Неудачная оценка' })).not.toHaveClass('ant-btn-loading'));
	expect(screen.queryByText('Оценка неверна')).not.toBeInTheDocument();
	expect(await screen.findByText('Ошибка сохранения')).toBeInTheDocument();
});
