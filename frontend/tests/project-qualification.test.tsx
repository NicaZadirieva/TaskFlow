import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { expect, it, vi } from 'vitest';
import ProjectQualificationEditor from '@/components/ui/project/widgets/ProjectQualificationEditor';
import getProjectQualificationSettings from '@/api/requests/project/get_qualification_settings/client/req';
import saveProjectQualificationSettings from '@/api/requests/project/save_qualification_settings/client/req';
import useQualificationEnabled from '@/hooks/useQualificationEnabled';

vi.mock('@/api/requests/project/get_qualification_settings/client/req');
vi.mock('@/api/requests/project/save_qualification_settings/client/req');
vi.mock('@/hooks/useQualificationEnabled');

it('saves coefficients for the project and keeps them when switching to standard mode', async () => {
	vi.mocked(useQualificationEnabled).mockReturnValue(true);
	vi.mocked(getProjectQualificationSettings).mockResolvedValue({
		mode: 'standard',
		coefficients: []
	});
	vi.mocked(saveProjectQualificationSettings).mockResolvedValue(undefined);
	render(
		<QueryClientProvider client={new QueryClient()}>
			<ProjectQualificationEditor projectId={42} />
		</QueryClientProvider>
	);
	const open = await screen.findByRole('button', {
		name: 'Настройки автоподбора'
	});
	await waitFor(() => expect(open).toBeEnabled());
	fireEvent.click(open);
	fireEvent.click(screen.getByRole('radio', { name: 'По коэффициентам' }));
	fireEvent.click(screen.getByRole('button', { name: 'Добавить коэффициент' }));
	fireEvent.change(screen.getByLabelText('Роль для коэффициента 1'), {
		target: { value: 'Backend' }
	});
	fireEvent.change(screen.getByRole('spinbutton', { name: 'Коэффициент 1' }), {
		target: { value: '0.85' }
	});
	fireEvent.click(screen.getByRole('button', { name: 'Сохранить' }));
	const coefficients = [{ role: 'Backend', level: 1, coefficient: 0.85 }];
	await waitFor(() =>
		expect(saveProjectQualificationSettings).toHaveBeenLastCalledWith(42, {
			mode: 'coefficients',
			coefficients
		})
	);
	await waitFor(() =>
		expect(screen.queryByRole('dialog')).not.toBeInTheDocument()
	);
	fireEvent.click(open);
	expect(screen.getByRole('radio', { name: 'По коэффициентам' })).toBeChecked();
	fireEvent.click(screen.getByRole('radio', { name: 'Стандартный расчёт' }));
	fireEvent.click(screen.getByRole('button', { name: 'Сохранить' }));
	await waitFor(() =>
		expect(saveProjectQualificationSettings).toHaveBeenLastCalledWith(42, {
			mode: 'standard',
			coefficients
		})
	);
});
