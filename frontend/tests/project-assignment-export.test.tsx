import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { afterEach, expect, it, vi } from 'vitest';
import ProjectAssignmentExport from '@/components/ui/project/features/ProjectAssignmentExport';
import getAssignmentHistoryExport from '@/api/requests/project/export_assignment_history/client/req';

vi.mock('@/utils/isMockEnabled', () => ({ default: () => false }));
afterEach(() => vi.unstubAllGlobals());

it('requests the full history for the selected project with credentials', async () => {
	const blob = new Blob(['history']);
	const fetch = vi.fn().mockResolvedValue({ ok: true, blob: async () => blob });
	vi.stubGlobal('fetch', fetch);
	expect(await getAssignmentHistoryExport(42, 'excel')).toBe(blob);
	expect(fetch).toHaveBeenCalledWith('/api/backend/project/42/assignment-history/export?format=excel', { credentials: 'include' });
});

it('shows export errors from the project page', async () => {
	vi.stubGlobal('fetch', vi.fn().mockResolvedValue(new Response(JSON.stringify({ detail: 'Project not found' }), { status: 404 })));
	render(<ProjectAssignmentExport projectId={42} />);
	await userEvent.click(screen.getByRole('button', { name: 'Экспорт CSV' }));
	expect(await screen.findByText('Project not found')).toBeVisible();
});
