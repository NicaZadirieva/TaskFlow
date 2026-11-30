import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { describe, expect, it, vi } from 'vitest';
import { ProjectTasksView } from '@/components/ui/project/widgets/ProjectTasksView';
import ProjectClientsEditor from '@/components/ui/project/widgets/ProjectClientsEditor';
import saveProjectClients from '@/api/requests/project/save_clients/client/req';

vi.mock('next/navigation', () => ({ useRouter: () => ({ refresh: vi.fn() }) }));
vi.mock('@/api/requests/project/save_clients/client/req');
vi.mock('@/components/ui/task/entities/TaskCreator', () => ({ default: () => null }));
vi.mock('@/components/ui/project/entities/ProjectTaskList', () => ({ default: () => null }));

const project = {
	id: 1, name: 'Проект', budget: null, budget_hours: null, deadline: null,
	progress: 0, preliminary_estimate: 0, tasks: [],
	clients: [
		{ user_id: 2, name: 'Анна', importance: 'primary' as const, job_title: 'Директор', phone: '+7 999 123-45-67', contact_topics: 'Договоры', contact_time: '10–18 МСК' },
		{ user_id: 3, name: 'Иван', importance: 'secondary' as const }
	]
};

describe('project clients', () => {
	it.each([true, false])('shows contact details, with importance labels only for staff (%s)', (canCreate) => {
		render(<ProjectTasksView project={project} canCreate={canCreate} tagsOptions={[]} />);
		expect(screen.getByText('Анна')).toBeInTheDocument();
		expect(screen.getByText('Иван')).toBeInTheDocument();
		expect(screen.getByText('Телефон: +7 999 123-45-67')).toBeInTheDocument();
		expect(screen.getByText('Должность: Директор')).toBeInTheDocument();
		expect(screen.getByText('По каким вопросам обращаться: Договоры')).toBeInTheDocument();
		expect(screen.getByText('Время для связи: 10–18 МСК')).toBeInTheDocument();
		expect(Boolean(screen.queryByText('Главные'))).toBe(canCreate);
		expect(Boolean(screen.queryByText('Второстепенные'))).toBe(canCreate);
	});

	it('saves contact details and removes clients', async () => {
		vi.mocked(saveProjectClients).mockResolvedValue(undefined);
		render(<ProjectClientsEditor project={project} options={[{ value: 2, label: 'Анна' }, { value: 3, label: 'Иван' }]} />);
		fireEvent.change(screen.getAllByLabelText('Телефон')[0], { target: { value: '+7 111' } });
		fireEvent.click(screen.getAllByRole('button', { name: 'Удалить клиента' })[1]);
		fireEvent.click(screen.getByRole('button', { name: 'Сохранить клиентов' }));
		await waitFor(() => expect(saveProjectClients).toHaveBeenCalledWith(1, [expect.objectContaining({ user_id: 2, phone: '+7 111', importance: 'primary' })]));
	});
});
