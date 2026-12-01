import { fireEvent, render, renderHook, screen, waitFor } from '@testing-library/react';
import { afterEach, beforeEach, expect, it, vi } from 'vitest';
import { StrictMode } from 'react';
import MobileUserTable from '@/components/ui/user/entities/MobileUserTable';
import DesktopUserTable from '@/components/ui/user/entities/DesktopUserTable';
import UserEditor from '@/components/ui/user/entities/UserEditor';
import UserCreator from '@/components/ui/user/features/UserCreator';
import RoleQualifications from '@/components/ui/user/features/RoleQualifications';
import { Button, Form } from 'antd';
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
	role: TenantRole.TEAM, isActive: true, hourlyRate: 150, qualifications: [{ role: 'Backend', level: 3 }]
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

it('maps qualification and preserves an explicit empty list when clearing it through the API', async () => {
	const mapped = fromUserDto({
		id: 4, name: user.name, login: user.login, email: user.email, role: TenantRole.TEAM,
		tenant_id: 1, is_active: true, hourly_rate: 150, qualifications: [{ role: 'Backend', level: 3 }]
	});
	expect(mapped.qualifications).toEqual([{ role: 'Backend', level: 3 }]);
	const fetchMock = vi.spyOn(globalThis, 'fetch').mockResolvedValue({ ok: true } as Response);
	await changeUserReq(4, { ...mapped, qualifications: [] });
	expect(JSON.parse(String(fetchMock.mock.calls[0][1]?.body)).qualifications).toEqual([]);
	await changeUserReq(4, { ...mapped, qualifications: undefined });
	expect(JSON.parse(String(fetchMock.mock.calls[1][1]?.body))).not.toHaveProperty('qualifications');
});

it('lets an owner clear qualification in the user editor', async () => {
	const onSave = vi.fn().mockResolvedValue(true);
	render(<UserEditor editingRecord={user} onSave={onSave} onReset={vi.fn()} qualificationEnabled />);
	fireEvent.click(screen.getByRole('button', { name: 'Удалить роль' }));
	fireEvent.click(screen.getByRole('button', { name: 'Сохранить' }));
	await waitFor(() => expect(onSave).toHaveBeenCalledWith(expect.objectContaining({ qualifications: [] })));
}, 15000);

it('omits qualification when editing while the feature is off', async () => {
	const onSave = vi.fn().mockResolvedValue(true);
	render(<UserEditor editingRecord={user} onSave={onSave} onReset={vi.fn()} />);
	expect(screen.queryByLabelText('Уровень квалификации')).not.toBeInTheDocument();
	fireEvent.click(screen.getByRole('button', { name: 'Сохранить' }));
	await waitFor(() => expect(onSave).toHaveBeenCalledWith(expect.objectContaining({ qualifications: undefined })));
});

it('submits qualification selected in the creation form', async () => {
	vi.mocked(createUserReq).mockResolvedValue(undefined);
	render(<UserCreator tenantId={1} />);
	fireEvent.change(screen.getByLabelText('Логин'), { target: { value: 'worker' } });
	fireEvent.change(screen.getByLabelText('Пароль'), { target: { value: 'password123' } });
	fireEvent.change(screen.getByLabelText('Имя'), { target: { value: 'Исполнитель' } });
	fireEvent.change(screen.getByLabelText('Email'), { target: { value: 'worker@example.test' } });
	fireEvent.click(await screen.findByRole('button', { name: 'Добавить квалификацию по роли' }));
	fireEvent.change(screen.getByLabelText('Рабочая роль'), { target: { value: 'Backend' } });
	fireEvent.mouseDown(screen.getByLabelText('Уровень квалификации'));
	fireEvent.click(await screen.findByText('Уровень 4'));
	fireEvent.click(screen.getByRole('button', { name: 'Создать' }));
	await waitFor(() => expect(createUserReq).toHaveBeenCalledWith(expect.objectContaining({ qualifications: [{ role: 'Backend', level: 4 }] })));
}, 15000);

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
	await waitFor(() => expect(onSave).toHaveBeenCalledWith(expect.objectContaining({ qualifications: [] })));
});

it('removes qualification when switching the creation role to client', async () => {
	render(<UserCreator tenantId={1} />);
	fireEvent.change(screen.getByLabelText('Логин'), { target: { value: 'client' } });
	fireEvent.change(screen.getByLabelText('Пароль'), { target: { value: 'password123' } });
	fireEvent.change(screen.getByLabelText('Имя'), { target: { value: 'Клиент' } });
	fireEvent.change(screen.getByLabelText('Email'), { target: { value: 'client@example.test' } });
	fireEvent.click(await screen.findByRole('button', { name: 'Добавить квалификацию по роли' }));
	fireEvent.change(screen.getByLabelText('Рабочая роль'), { target: { value: 'Backend' } });
	fireEvent.mouseDown(screen.getByLabelText('Уровень квалификации'));
	fireEvent.click(await screen.findByText('Уровень 4'));
	fireEvent.mouseDown(screen.getByLabelText('Роль'));
	fireEvent.click(await screen.findByText('CLIENT', { selector: '.ant-select-item-option-content' }));
	expect(screen.queryByLabelText('Уровень квалификации')).not.toBeInTheDocument();
	fireEvent.click(screen.getByRole('button', { name: 'Создать' }));
	await waitFor(() => expect(createUserReq).toHaveBeenCalledWith(expect.objectContaining({ role: TenantRole.CLIENT, qualifications: undefined })));
}, 15000);

it('preserves separate qualification levels for two working roles', async () => {
	const onSave = vi.fn().mockResolvedValue(true);
	const qualifications = [{ role: 'Backend', level: 4 }, { role: 'QA', level: 2 }];
	render(<UserEditor editingRecord={{ ...user, qualifications }} onSave={onSave} onReset={vi.fn()} qualificationEnabled />);
	await waitFor(() => expect(screen.getByDisplayValue('Backend')).toBeVisible());
	expect(screen.getByDisplayValue('QA')).toBeVisible();
	fireEvent.click(screen.getByRole('button', { name: 'Сохранить' }));
	await waitFor(() => expect(onSave).toHaveBeenCalledWith(expect.objectContaining({ qualifications })));
});

it('prefills qualifications when opening and reopening the user editor', async () => {
	const props = { onSave: vi.fn().mockResolvedValue(true), onReset: vi.fn(), qualificationEnabled: true };
	const { rerender } = render(<StrictMode><UserEditor {...props} editingRecord={null} /></StrictMode>);
	rerender(<StrictMode><UserEditor {...props} editingRecord={user} /></StrictMode>);
	await waitFor(() => expect(screen.getByDisplayValue('Backend')).toBeVisible());
	expect(screen.getByText('Уровень 3')).toBeVisible();
	fireEvent.click(screen.getByRole('button', { name: 'Отмена' }));
	rerender(<StrictMode><UserEditor {...props} editingRecord={null} /></StrictMode>);
	await waitFor(() => expect(screen.queryByRole('dialog')).not.toBeInTheDocument());
	const nextUser = { ...user, id: 5, qualifications: [{ role: 'QA', level: 2 }] };
	rerender(<StrictMode><UserEditor {...props} editingRecord={nextUser} /></StrictMode>);
	await waitFor(() => expect(screen.getByDisplayValue('QA')).toBeVisible());
	expect(screen.getByText('Уровень 2')).toBeVisible();
	expect(screen.queryByDisplayValue('Backend')).not.toBeInTheDocument();
}, 15000);

it('prefills qualifications when capabilities load after opening the editor', async () => {
	const props = { editingRecord: user, onSave: vi.fn().mockResolvedValue(true), onReset: vi.fn() };
	const { rerender } = render(<UserEditor {...props} />);
	rerender(<UserEditor {...props} qualificationEnabled />);
	await waitFor(() => expect(screen.getByDisplayValue('Backend')).toBeVisible());
	expect(screen.getByText('Уровень 3')).toBeVisible();
});

it('prefills qualifications when the selected user changes in an open editor', async () => {
	const props = { onSave: vi.fn().mockResolvedValue(true), onReset: vi.fn(), qualificationEnabled: true };
	const { rerender } = render(<UserEditor {...props} editingRecord={user} />);
	await waitFor(() => expect(screen.getByDisplayValue('Backend')).toBeVisible());
	rerender(<UserEditor {...props} editingRecord={{ ...user, id: 5, qualifications: [{ role: 'QA', level: 2 }] }} />);
	await waitFor(() => expect(screen.getByDisplayValue('QA')).toBeVisible());
	expect(screen.getByText('Уровень 2')).toBeVisible();
}, 15000);

it('requires a working role for a qualification level', async () => {
	const onFinish = vi.fn();
	render(<Form onFinish={onFinish} initialValues={{ qualifications: [{ level: 4 }] }}>
		<RoleQualifications />
		<Button htmlType="submit">Отправить</Button>
	</Form>);
	fireEvent.click(screen.getByRole('button', { name: 'Отправить' }));
	expect(await screen.findByText('Введите рабочую роль (до 15 символов)')).toBeVisible();
	expect(onFinish).not.toHaveBeenCalled();
});

it('rejects duplicate working roles after trimming whitespace', async () => {
	const onFinish = vi.fn();
	render(<Form onFinish={onFinish} initialValues={{ qualifications: [
		{ role: 'Backend', level: 4 }, { role: ' Backend ', level: 2 }
	] }}>
		<RoleQualifications />
		<Button htmlType="submit">Отправить</Button>
	</Form>);
	fireEvent.click(screen.getByRole('button', { name: 'Отправить' }));
	expect(await screen.findByText('Рабочие роли не должны повторяться')).toBeVisible();
	expect(onFinish).not.toHaveBeenCalled();
});

it('hides historical client qualification in both user lists', () => {
	const client = { ...user, role: TenantRole.CLIENT, qualifications: [{ role: 'Backend', level: 5 }] };
	const mobile = render(<MobileUserTable dataSource={[client]} qualificationEnabled />);
	expect(screen.queryByText('Квалификация:', { exact: false })).not.toBeInTheDocument();
	mobile.unmount();
	render(<DesktopUserTable dataSource={[client]} qualificationEnabled />);
	expect(screen.queryByRole('cell', { name: '5' })).not.toBeInTheDocument();
	expect(screen.getByRole('cell', { name: '—' })).toBeInTheDocument();
});
