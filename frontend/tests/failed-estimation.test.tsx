import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { beforeEach, expect, it, vi } from 'vitest';
import FailedEstimation from '@/components/ui/task/features/FailedEstimation';
import markEstimationFailed from '@/api/requests/task/mark_estimation_failed/client/req';
import clearEstimationFailed from '@/api/requests/task/clear_estimation_failed/client/req';
import { TenantRole } from '@/api/types/user.types';

vi.mock('@/api/requests/task/mark_estimation_failed/client/req');
vi.mock('@/api/requests/task/clear_estimation_failed/client/req');
vi.mock('next/navigation', () => ({ useRouter: () => ({ refresh: vi.fn() }) }));

function renderAction(role: TenantRole, failed = false) {
	return render(<QueryClientProvider client={new QueryClient()}>
		<FailedEstimation taskId={42} role={role} failed={failed} />
	</QueryClientProvider>);
}

beforeEach(() => {
	vi.mocked(markEstimationFailed).mockReset();
	vi.mocked(clearEstimationFailed).mockReset();
});

it.each([TenantRole.OWNER])('persists and displays the marker for %s', async (role) => {
	vi.mocked(markEstimationFailed).mockResolvedValue();
	renderAction(role);
	await userEvent.click(screen.getByRole('button', { name: 'Неудачная оценка' }));
	expect(markEstimationFailed).toHaveBeenCalledWith(42);
	await waitFor(() => expect(screen.getByRole('button')).toHaveAttribute('aria-pressed', 'true'));
	await userEvent.click(screen.getByRole('button'));
	expect(clearEstimationFailed).toHaveBeenCalledWith(42);
	await waitFor(() => expect(screen.getByRole('button')).toHaveAttribute('aria-pressed', 'false'));
});

it.each([TenantRole.CLIENT, TenantRole.TEAM])('hides the action and marker from %s', (role) => {
	renderAction(role, true);
	expect(screen.queryByRole('button')).not.toBeInTheDocument();
});

it('restores a persisted marker', () => {
	renderAction(TenantRole.OWNER, true);
	expect(screen.getByRole('button')).toHaveAttribute('aria-pressed', 'true');
	expect(markEstimationFailed).not.toHaveBeenCalled();
});

it('retains the action when persistence fails', async () => {
	vi.mocked(markEstimationFailed).mockRejectedValue(new Error('Ошибка сохранения'));
	renderAction(TenantRole.OWNER);
	await userEvent.click(screen.getByRole('button', { name: 'Неудачная оценка' }));
	await waitFor(() => expect(screen.getByRole('button', { name: 'Неудачная оценка' })).not.toHaveClass('ant-btn-loading'));
	expect(screen.getByRole('button')).toHaveAttribute('aria-pressed', 'false');
	expect(await screen.findByText('Ошибка сохранения')).toBeInTheDocument();
});

it('keeps the persisted marker when clearing fails', async () => {
	vi.mocked(clearEstimationFailed).mockRejectedValue(new Error('Ошибка снятия'));
	renderAction(TenantRole.OWNER, true);
	await userEvent.click(screen.getByRole('button'));
	expect(await screen.findByText('Ошибка снятия')).toBeInTheDocument();
	expect(screen.getByRole('button')).toHaveAttribute('aria-pressed', 'true');
});

it('clears a persisted marker', async () => {
	vi.mocked(clearEstimationFailed).mockResolvedValue();
	renderAction(TenantRole.OWNER, true);
	await userEvent.click(screen.getByRole('button'));
	expect(clearEstimationFailed).toHaveBeenCalledWith(42);
	await waitFor(() => expect(screen.getByRole('button')).toHaveAttribute('aria-pressed', 'false'));
});
