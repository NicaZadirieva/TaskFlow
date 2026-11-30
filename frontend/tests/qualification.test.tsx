import { fireEvent, render, renderHook, screen, waitFor } from '@testing-library/react';
import { afterEach, beforeEach, expect, it, vi } from 'vitest';
import MobileUserTable from '@/components/ui/user/entities/MobileUserTable';
import DesktopUserTable from '@/components/ui/user/entities/DesktopUserTable';
import UserEditor from '@/components/ui/user/entities/UserEditor';
import UserCreator from '@/components/ui/user/features/UserCreator';
import FitQualificationSummary from '@/components/ui/task/features/FitQualificationSummary';
import { TenantRole, type User } from '@/entities/user.interface';
import { fromUserDto } from '@/api/dto/user/get_users/mappers/fromUserDto';
import changeUserReq from '@/api/requests/user/change_user/client/req';
import createUserReq from '@/api/requests/user/create_user/client/req';
import getFitEstimateOptions from '@/api/requests/task/fit_estimate_options/client/req';
import useQualificationEnabled from '@/hooks/useQualificationEnabled';
import isMockEnabled from '@/utils/isMockEnabled';

vi.mock('next/navigation', () => ({ useRouter: () => ({ push: vi.fn(), refresh: vi.fn() }) }));
vi.mock('@/api/requests/user/create_user/client/req');
vi.mock('@/api/requests/task/fit_estimate_options/client/req');
vi.mock('@/utils/isMockEnabled');

const user: User = {
	id: 4, name: 'Исполнитель', login: 'worker', email: 'worker@example.test',
	role: TenantRole.TEAM, isActive: true, hourlyRate: 150, qualificationLevel: 3
};

beforeEach(() => {
	vi.clearAllMocks();
	vi.mocked(getFitEstimateOptions).mockResolvedValue({ qualification_enabled: true });
	vi.mocked(isMockEnabled).mockReturnValue(false);
});
afterEach(() => vi.restoreAllMocks());

it('uses server capabilities and hides qualification on old or unavailable backends', async () => {
	const enabled = renderHook(() => useQualificationEnabled());
	await waitFor(() => expect(enabled.result.current).toBe(true));
	enabled.unmount();
	vi.mocked(getFitEstimateOptions).mockRejectedValue(new Error('404'));
	const unavailable = renderHook(() => useQualificationEnabled());
	await waitFor(() => expect(getFitEstimateOptions).toHaveBeenCalledTimes(2));
	expect(unavailable.result.current).toBe(false);
});

it('does not request owner capabilities for users without editing access', () => {
	const { result } = renderHook(() => useQualificationEnabled(false));
	expect(result.current).toBe(false);
	expect(getFitEstimateOptions).not.toHaveBeenCalled();
});

it('maps qualification and preserves explicit null when clearing it through the API', async () => {
	const mapped = fromUserDto({
		id: 4, name: user.name, login: user.login, email: user.email, role: TenantRole.TEAM,
		tenant_id: 1, is_active: true, hourly_rate: 150, qualification_level: 3
	});
	expect(mapped.qualificationLevel).toBe(3);
	const fetchMock = vi.spyOn(globalThis, 'fetch').mockResolvedValue({ ok: true } as Response);
	await changeUserReq(4, { ...mapped, qualificationLevel: null });
	expect(JSON.parse(String(fetchMock.mock.calls[0][1]?.body)).qualification_level).toBeNull();
	await changeUserReq(4, { ...mapped, qualificationLevel: undefined });
	expect(JSON.parse(String(fetchMock.mock.calls[1][1]?.body))).not.toHaveProperty('qualification_level');
});

it('lets an owner clear qualification in the user editor', async () => {
	const onSave = vi.fn().mockResolvedValue(true);
	render(<UserEditor editingRecord={user} onSave={onSave} onReset={vi.fn()} qualificationEnabled />);
	const level = screen.getByLabelText('Уровень квалификации');
	const select = level.closest('.ant-select');
	fireEvent.click(select!.querySelector('.ant-select-clear')!);
	fireEvent.click(screen.getByRole('button', { name: 'Сохранить' }));
	await waitFor(() => expect(onSave).toHaveBeenCalledWith(expect.objectContaining({ qualificationLevel: null })));
});

it('omits qualification when editing while the feature is off', async () => {
	const onSave = vi.fn().mockResolvedValue(true);
	render(<UserEditor editingRecord={user} onSave={onSave} onReset={vi.fn()} />);
	expect(screen.queryByLabelText('Уровень квалификации')).not.toBeInTheDocument();
	fireEvent.click(screen.getByRole('button', { name: 'Сохранить' }));
	await waitFor(() => expect(onSave).toHaveBeenCalledWith(expect.objectContaining({ qualificationLevel: undefined })));
});

it('submits qualification selected in the creation form', async () => {
	vi.mocked(createUserReq).mockResolvedValue(undefined);
	render(<UserCreator tenantId={1} />);
	fireEvent.change(screen.getByLabelText('Логин'), { target: { value: 'worker' } });
	fireEvent.change(screen.getByLabelText('Пароль'), { target: { value: 'password123' } });
	fireEvent.change(screen.getByLabelText('Имя'), { target: { value: 'Исполнитель' } });
	fireEvent.change(screen.getByLabelText('Email'), { target: { value: 'worker@example.test' } });
	fireEvent.mouseDown(await screen.findByLabelText('Уровень квалификации'));
	fireEvent.click(await screen.findByText('Уровень 4'));
	fireEvent.click(screen.getByRole('button', { name: 'Создать' }));
	await waitFor(() => expect(createUserReq).toHaveBeenCalledWith(expect.objectContaining({ qualification_level: 4 })));
});

it('shows unknown qualification separately from hours and budget', () => {
	render(<FitQualificationSummary value={{ score: '0', risk: 'unknown' }} />);
	expect(screen.getByText('Квалификация: не указана', { exact: false })).toBeVisible();
	expect(screen.getByText('Риск неизвестен')).toBeVisible();
});

it('hides client qualification in the editor and clears it when saving', async () => {
	const onSave = vi.fn().mockResolvedValue(true);
	render(<UserEditor editingRecord={{ ...user, role: TenantRole.CLIENT }} onSave={onSave} onReset={vi.fn()} qualificationEnabled />);
	expect(screen.queryByLabelText('Уровень квалификации')).not.toBeInTheDocument();
	fireEvent.click(screen.getByRole('button', { name: 'Сохранить' }));
	await waitFor(() => expect(onSave).toHaveBeenCalledWith(expect.objectContaining({ qualificationLevel: null })));
});

it('removes qualification when switching the creation role to client', async () => {
	render(<UserCreator tenantId={1} />);
	fireEvent.change(screen.getByLabelText('Логин'), { target: { value: 'client' } });
	fireEvent.change(screen.getByLabelText('Пароль'), { target: { value: 'password123' } });
	fireEvent.change(screen.getByLabelText('Имя'), { target: { value: 'Клиент' } });
	fireEvent.change(screen.getByLabelText('Email'), { target: { value: 'client@example.test' } });
	fireEvent.mouseDown(await screen.findByLabelText('Уровень квалификации'));
	fireEvent.click(await screen.findByText('Уровень 4'));
	fireEvent.mouseDown(screen.getByLabelText('Роль'));
	fireEvent.click(await screen.findByText('CLIENT', { selector: '.ant-select-item-option-content' }));
	expect(screen.queryByLabelText('Уровень квалификации')).not.toBeInTheDocument();
	fireEvent.click(screen.getByRole('button', { name: 'Создать' }));
	await waitFor(() => expect(createUserReq).toHaveBeenCalledWith(expect.objectContaining({ role: TenantRole.CLIENT, qualification_level: undefined })));
});

it('hides historical client qualification in both user lists', () => {
	const client = { ...user, role: TenantRole.CLIENT, qualificationLevel: 5 };
	const mobile = render(<MobileUserTable dataSource={[client]} qualificationEnabled />);
	expect(screen.queryByText('Квалификация:', { exact: false })).not.toBeInTheDocument();
	mobile.unmount();
	render(<DesktopUserTable dataSource={[client]} qualificationEnabled />);
	expect(screen.queryByRole('cell', { name: '5' })).not.toBeInTheDocument();
	expect(screen.getByRole('cell', { name: '—' })).toBeInTheDocument();
});
