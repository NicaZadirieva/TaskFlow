import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { beforeEach, expect, it, vi } from 'vitest';
import EmailInvitationForm from '@/components/ui/assignees/features/EmailInvitationForm';
import AcceptInvitationForm from '@/components/ui/assignees/features/AcceptInvitationForm';
import inviteToTask from '@/api/requests/invitation/task/client/req';
import acceptInvitation from '@/api/requests/invitation/accept/client/req';
import InvitationAcceptanceError from '@/api/requests/invitation/accept/error';

vi.mock('@/api/requests/invitation/task/client/req');
vi.mock('@/api/requests/invitation/accept/client/req');

beforeEach(() => vi.resetAllMocks());

const fill = async (
	user: ReturnType<typeof userEvent.setup>,
	input: HTMLElement,
	value: string
) => {
	await user.click(input);
	await user.paste(value);
};

it.each(['assigned', 'invited'])(
	'invites by email and refreshes task data for %s',
	async (status) => {
		vi.mocked(inviteToTask).mockResolvedValue({ status });
		const client = new QueryClient();
		const invalidate = vi.spyOn(client, 'invalidateQueries');
		const onSuccess = vi.fn();
		render(
			<QueryClientProvider client={client}>
				<EmailInvitationForm taskId={7} onSuccess={onSuccess} />
			</QueryClientProvider>
		);
		const user = userEvent.setup();
		await user.click(
			screen.getByRole('button', { name: 'Пригласить по email' })
		);
		await fill(user, screen.getByLabelText('Email'), 'member@example.com');
		await user.click(screen.getByRole('button', { name: 'Пригласить' }));
		await waitFor(() => expect(onSuccess).toHaveBeenCalledOnce());
		expect(inviteToTask).toHaveBeenCalledWith({
			task_id: 7,
			email: 'member@example.com',
			role_in_task: 'Backend',
			planned: 1
		});
		expect(invalidate).toHaveBeenCalledWith({ queryKey: ['tasks'] });
	}
);

it('keeps the invitation form open when delivery fails', async () => {
	vi.mocked(inviteToTask).mockRejectedValue(new Error('SMTP unavailable'));
	const onSuccess = vi.fn();
	render(
		<QueryClientProvider client={new QueryClient()}>
			<EmailInvitationForm taskId={7} onSuccess={onSuccess} />
		</QueryClientProvider>
	);
	const user = userEvent.setup();
	await user.click(screen.getByRole('button', { name: 'Пригласить по email' }));
	await fill(user, screen.getByLabelText('Email'), 'member@example.com');
	await user.click(screen.getByRole('button', { name: 'Пригласить' }));
	await screen.findByText('SMTP unavailable');
	expect(onSuccess).not.toHaveBeenCalled();
	expect(screen.getByLabelText('Email')).toHaveValue('member@example.com');
});

it('registers using the invitation token and offers login', async () => {
	vi.mocked(acceptInvitation).mockResolvedValue();
	window.history.replaceState(
		null,
		'',
		'/login/invitation?token=invitation-token'
	);
	render(<AcceptInvitationForm token="invitation-token" />);
	const user = userEvent.setup();
	await fill(user, screen.getByLabelText('Имя'), 'Анна');
	await fill(user, screen.getByLabelText('Пароль'), 'strong-password');
	await fill(
		user,
		screen.getByLabelText('Повторите пароль'),
		'strong-password'
	);
	await user.click(screen.getByRole('checkbox'));
	await user.click(
		screen.getByRole('button', {
			name: 'Принять приглашение и зарегистрироваться'
		})
	);
	expect(
		await screen.findByRole('link', { name: 'Войти в TaskFlow' })
	).toHaveAttribute('href', '/login');
	expect(acceptInvitation).toHaveBeenCalledWith({
		token: 'invitation-token',
		name: 'Анна',
		password: 'strong-password'
	});
	expect(window.location.search).toBe('');
});

it('shows an expired invitation error without reporting registration success', async () => {
	vi.mocked(acceptInvitation).mockRejectedValue(
		new InvitationAcceptanceError(410, 'Ссылка истекла')
	);
	render(<AcceptInvitationForm token="expired-token" />);
	const user = userEvent.setup();
	await fill(user, screen.getByLabelText('Имя'), 'Анна');
	await fill(user, screen.getByLabelText('Пароль'), 'strong-password');
	await fill(
		user,
		screen.getByLabelText('Повторите пароль'),
		'strong-password'
	);
	await user.click(screen.getByRole('checkbox'));
	await user.click(
		screen.getByRole('button', {
			name: 'Принять приглашение и зарегистрироваться'
		})
	);
	expect(
		await screen.findByRole('heading', {
			name: 'Приглашение недействительно или истекло'
		})
	).toBeVisible();
	expect(
		screen.queryByText('Готово! Назначение на задачу создано')
	).not.toBeInTheDocument();
});

it('shows an invalid invitation without a registration form when token is missing', () => {
	render(<AcceptInvitationForm token="" />);
	expect(
		screen.getByRole('heading', {
			name: 'Приглашение недействительно или истекло'
		})
	).toBeVisible();
	expect(screen.queryByLabelText('Пароль')).not.toBeInTheDocument();
});

it.each([409, 422])(
	'preserves registration values after HTTP %s',
	async (status) => {
		vi.mocked(acceptInvitation).mockRejectedValue(
			new InvitationAcceptanceError(status, 'Проверьте данные приглашения')
		);
		render(<AcceptInvitationForm token="invitation-token" />);
		const user = userEvent.setup();
		await fill(user, screen.getByLabelText('Имя'), 'Анна');
		await fill(user, screen.getByLabelText('Пароль'), 'strong-password');
		await fill(
			user,
			screen.getByLabelText('Повторите пароль'),
			'strong-password'
		);
		await user.click(screen.getByRole('checkbox'));
		await user.click(
			screen.getByRole('button', {
				name: 'Принять приглашение и зарегистрироваться'
			})
		);
		expect(await screen.findByRole('alert')).toHaveTextContent(
			'Проверьте данные приглашения'
		);
		expect(screen.getByLabelText('Имя')).toHaveValue('Анна');
		expect(screen.getByLabelText('Пароль')).toHaveValue('strong-password');
		expect(
			screen.getByRole('button', {
				name: 'Принять приглашение и зарегистрироваться'
			})
		).toBeEnabled();
	}
);

it('blocks passwords above the UTF-8 byte limit and requires confirmation and consent', async () => {
	render(<AcceptInvitationForm token="invitation-token" />);
	const user = userEvent.setup();
	const submit = screen.getByRole('button', {
		name: 'Принять приглашение и зарегистрироваться'
	});
	expect(submit).toBeDisabled();
	await fill(user, screen.getByLabelText('Имя'), 'Анна');
	await fill(user, screen.getByLabelText('Пароль'), 'я'.repeat(37));
	await fill(user, screen.getByLabelText('Повторите пароль'), 'я'.repeat(37));
	await user.click(screen.getByRole('checkbox'));
	expect(submit).toBeDisabled();
	expect(acceptInvitation).not.toHaveBeenCalled();
});
