import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { beforeEach, expect, it, vi } from 'vitest';
import EmailInvitationForm from '@/components/ui/assignees/features/EmailInvitationForm';
import AcceptInvitationForm from '@/components/ui/assignees/features/AcceptInvitationForm';
import inviteToTask from '@/api/requests/invitation/task/client/req';
import acceptInvitation from '@/api/requests/invitation/accept/client/req';

vi.mock('@/api/requests/invitation/task/client/req');
vi.mock('@/api/requests/invitation/accept/client/req');

beforeEach(() => vi.resetAllMocks());

it.each(['assigned', 'invited'])('invites by email and refreshes task data for %s', async (status) => {
	vi.mocked(inviteToTask).mockResolvedValue({ status });
	const client = new QueryClient();
	const invalidate = vi.spyOn(client, 'invalidateQueries');
	const onSuccess = vi.fn();
	render(<QueryClientProvider client={client}><EmailInvitationForm taskId={7} onSuccess={onSuccess} /></QueryClientProvider>);
	const user = userEvent.setup();
	await user.click(screen.getByRole('button', { name: 'Пригласить по email' }));
	await user.type(screen.getByLabelText('Email'), 'member@example.com');
	await user.click(screen.getByRole('button', { name: 'Пригласить' }));
	await waitFor(() => expect(onSuccess).toHaveBeenCalledOnce());
	expect(inviteToTask).toHaveBeenCalledWith({ task_id: 7, email: 'member@example.com', role_in_task: 'Backend', planned: 1 });
	expect(invalidate).toHaveBeenCalledWith({ queryKey: ['tasks'] });
});

it('keeps the invitation form open when delivery fails', async () => {
	vi.mocked(inviteToTask).mockRejectedValue(new Error('SMTP unavailable'));
	const onSuccess = vi.fn();
	render(<QueryClientProvider client={new QueryClient()}><EmailInvitationForm taskId={7} onSuccess={onSuccess} /></QueryClientProvider>);
	const user = userEvent.setup();
	await user.click(screen.getByRole('button', { name: 'Пригласить по email' }));
	await user.type(screen.getByLabelText('Email'), 'member@example.com');
	await user.click(screen.getByRole('button', { name: 'Пригласить' }));
	await screen.findByText('SMTP unavailable');
	expect(onSuccess).not.toHaveBeenCalled();
	expect(screen.getByLabelText('Email')).toHaveValue('member@example.com');
});

it('registers using the invitation token and offers login', async () => {
	vi.mocked(acceptInvitation).mockResolvedValue();
	render(<AcceptInvitationForm token="invitation-token" />);
	const user = userEvent.setup();
	await user.type(screen.getByLabelText('Имя'), 'Анна');
	await user.type(screen.getByLabelText('Пароль'), 'strong-password');
	await user.click(screen.getByRole('button', { name: 'Зарегистрироваться и принять приглашение' }));
	expect(await screen.findByRole('link', { name: 'Войти в TaskFlow' })).toHaveAttribute('href', '/login');
	expect(acceptInvitation).toHaveBeenCalledWith({ token: 'invitation-token', name: 'Анна', password: 'strong-password' });
});

it('shows an expired invitation error without reporting registration success', async () => {
	vi.mocked(acceptInvitation).mockRejectedValue(new Error('Ссылка истекла'));
	render(<AcceptInvitationForm token="expired-token" />);
	const user = userEvent.setup();
	await user.type(screen.getByLabelText('Имя'), 'Анна');
	await user.type(screen.getByLabelText('Пароль'), 'strong-password');
	await user.click(screen.getByRole('button', { name: 'Зарегистрироваться и принять приглашение' }));
	expect(await screen.findByText('Ссылка истекла')).toBeVisible();
	expect(screen.queryByRole('link', { name: 'Войти в TaskFlow' })).not.toBeInTheDocument();
});
