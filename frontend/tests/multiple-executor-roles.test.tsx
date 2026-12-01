import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import UpdateTimeCostModal from '@/components/ui/assignees/features/UpdateTimeCostModal';
import addHours from '@/api/requests/executor/add_hours/client/req';
import { expect, it, vi } from 'vitest';
import updateTask from '@/api/requests/task/update_task/client/req';
import isMockEnabled from '@/utils/isMockEnabled';
import { fromTaskOut } from '@/api/dto/task/get_tasks/mapper/fromTaskOut';

vi.mock('@/utils/isMockEnabled');
vi.mock('@/api/requests/executor/add_hours/client/req');

it('saves only the new role when a specialist already has a saved assignment', async () => {
    vi.mocked(isMockEnabled).mockReturnValue(false);
    const fetchMock = vi.fn().mockResolvedValue({ ok: true, json: async () => ({ version: 2 }) });
    const originalFetch = globalThis.fetch;
    vi.stubGlobal('fetch', fetchMock);
    try {
        const task = fromTaskOut({
            id: 3, tenant_id: 1, title: 'Two roles', status: 'OPEN', priority: 'medium',
            created_by: 1, created_at: '2026-12-01T10:00:00', tags: [], overdue_days: 0,
            executors: [{ id: 8, user_id: 4, name: 'Specialist', login: 'specialist',
                email: 'specialist@example.test', role_in_task: 'Backend', is_active: true,
                removed: false, hours: 2, planned: 5 }]
        });
        task.assignees.push({ ...task.assignees[0], id: undefined, roleInTask: 'QA', hours: 0, planned: 1 });
        await updateTask(task, 1);
        const body = JSON.parse(fetchMock.mock.calls[0][1].body);
        expect(body.new_executors).toHaveLength(1);
        expect(body.new_executors[0]).toMatchObject({ user_id: 4, role_in_task: 'QA', hours: 0, planned: 1 });
    } finally {
        vi.stubGlobal('fetch', originalFetch);
    }
});


it('records hours for the selected role of the same specialist', async () => {
    vi.mocked(addHours).mockResolvedValue(undefined);
    const client = new QueryClient();
    const user = userEvent.setup();
    const backend = { id: 8, userId: 4, userName: 'Specialist', login: 'specialist',
        email: 'specialist@example.test', roleInTask: 'Backend', isActive: true };
    const qa = { ...backend, id: 9, roleInTask: 'QA' };
    render(<QueryClientProvider client={client}><UpdateTimeCostModal open taskId={3}
        assignee={backend} assignees={[backend, qa]} onClose={vi.fn()} /></QueryClientProvider>);
    await user.click(screen.getByRole('combobox', { name: 'Роль для учёта часов' }));
    await user.click(screen.getByText('QA', { selector: '.ant-select-item-option-content' }));
    const { fireEvent } = await import('@testing-library/react');
    fireEvent.change(screen.getByLabelText('Дата и время начала у специалиста'), { target: { value: '2026-12-01T10:00' } });
    const inputs = screen.getAllByRole('spinbutton');
    fireEvent.change(inputs[0], { target: { value: '1' } });
    await user.click(screen.getByRole('button', { name: 'Сохранить' }));
    await waitFor(() => expect(addHours).toHaveBeenCalledWith(expect.objectContaining({ id: 9, user_id: 4, task_id: 3 })));
    client.clear();
}, 15_000);
