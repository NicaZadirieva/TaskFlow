import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { beforeEach, expect, it, vi } from 'vitest';
import LoginPage from '@/app/login/page';
import { loginAction } from '@/app/login/api/actions';

const { replace } = vi.hoisted(() => ({ replace: vi.fn() }));
vi.mock('next/navigation', () => ({ useRouter: () => ({ replace }) }));
vi.mock('@/app/login/api/actions', () => ({ loginAction: vi.fn() }));

beforeEach(() => vi.resetAllMocks());

it('waits for a tenant choice and logs into the selected organization', async () => {
	vi.mocked(loginAction).mockResolvedValueOnce({ tenants: [
		{ tenant_id: 1, name: 'One', slug: 'one' },
		{ tenant_id: 2, name: 'Two', slug: 'two' }
	] }).mockResolvedValueOnce({ success: true, redirectTo: '/projects' });
	render(<LoginPage />);
	const user = userEvent.setup();
	await user.click(screen.getByPlaceholderText('email'));
	await user.paste('shared@example.com');
	await user.click(screen.getByPlaceholderText('Пароль'));
	await user.paste('password');
	await user.click(screen.getByRole('button', { name: 'Войти' }));
	const selection = await screen.findByRole('combobox');
	expect(screen.getByRole('button', { name: 'Войти' })).toBeDisabled();
	expect(replace).not.toHaveBeenCalled();
	await user.click(selection);
	await user.click(await screen.findByText('Two (two)'));
	await user.click(screen.getByRole('button', { name: 'Войти' }));
	await waitFor(() => expect(replace).toHaveBeenCalledWith('/projects'));
	expect(loginAction).toHaveBeenLastCalledWith('shared@example.com', 'password', 2);
});

it('discards tenant choices when the email changes', async () => {
	vi.mocked(loginAction).mockResolvedValue({ tenants: [
		{ tenant_id: 1, name: 'One', slug: 'one' },
		{ tenant_id: 2, name: 'Two', slug: 'two' }
	] });
	render(<LoginPage />);
	const user = userEvent.setup();
	await user.click(screen.getByPlaceholderText('email'));
	await user.paste('shared@example.com');
	await user.click(screen.getByPlaceholderText('Пароль'));
	await user.paste('password');
	await user.click(screen.getByRole('button', { name: 'Войти' }));
	await screen.findByRole('combobox');
	await user.clear(screen.getByPlaceholderText('email'));
	expect(screen.queryByRole('combobox')).not.toBeInTheDocument();
	expect(screen.getByRole('button', { name: 'Войти' })).toBeEnabled();
});
