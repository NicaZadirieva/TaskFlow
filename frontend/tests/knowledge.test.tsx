import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { describe, expect, it, vi } from 'vitest';
import ProjectKnowledge from '@/components/ui/knowledge/widgets/ProjectKnowledge';
import TaskKnowledgeSelection from '@/components/ui/knowledge/features/TaskKnowledgeSelection';
import KnowledgeSettings from '@/components/ui/knowledge/features/KnowledgeSettings';
import KnowledgeNotification from '@/components/ui/task/features/KnowledgeNotification';
import ProjectTaskList from '@/components/ui/project/entities/ProjectTaskList';
import markKnowledgeViewed from '@/api/requests/knowledge/mark_viewed/client/req';
import { knowledgePreview, awaitsKnowledgeResolution } from '@/utils/knowledgePreview';
import updateKnowledge from '@/api/requests/knowledge/update_knowledge/client/req';
import readKnowledgeEvent from '@/api/requests/knowledge/read_event/client/req';
import KnowledgeEventNotification from '@/components/ui/task/features/KnowledgeEventNotification';
import getOwnKnowledgeTasks from '@/api/requests/knowledge/get_own_tasks/client/req';
import saveOwnKnowledgeTasks from '@/api/requests/knowledge/save_own_tasks/client/req';
import KnowledgeTaskLinks from '@/components/ui/knowledge/features/KnowledgeTaskLinks';
import getKnowledge from '@/api/requests/knowledge/get_knowledge/client/req';
import getProjectKnowledgeNeeds from '@/api/requests/knowledge/get_project_needs/client/req';
import getKnowledgeActivity from '@/api/requests/knowledge/get_activity/client/req';
import updateProjectKnowledgeNeed from '@/api/requests/knowledge/update_project_need/client/req';
import getTaskKnowledge from '@/api/requests/knowledge/get_task_knowledge/client/req';
import saveTaskKnowledge from '@/api/requests/knowledge/save_task_knowledge/client/req';
import createAnswer from '@/api/requests/knowledge/create_answer/client/req';
import resolveQuestion from '@/api/requests/knowledge/resolve_question/client/req';
import getKnowledgeSettings from '@/api/requests/tenant/get_knowledge_settings/client/req';
import saveKnowledgeSettings from '@/api/requests/tenant/save_knowledge_settings/client/req';
import { TenantRole } from '@/api/types/user.types';
import type { Knowledge } from '@/api/types/knowledge.types';

vi.mock('next/navigation', () => ({ useRouter: () => ({ refresh: vi.fn() }) }));
vi.mock('@/api/requests/knowledge/get_knowledge/client/req');
vi.mock('@/api/requests/knowledge/get_events/client/req', () => ({ default: vi.fn(async () => []) }));
vi.mock('@/api/requests/knowledge/get_project_needs/client/req', () => ({ default: vi.fn(async () => []) }));
vi.mock('@/api/requests/knowledge/get_activity/client/req', () => ({ default: vi.fn(async () => []) }));
vi.mock('@/api/requests/knowledge/update_project_need/client/req', () => ({ default: vi.fn(async () => undefined) }));
vi.mock('@/api/requests/knowledge/get_own_tasks/client/req', () => ({ default: vi.fn(async () => []) }));
vi.mock('@/api/requests/knowledge/save_own_tasks/client/req');
vi.mock('@/api/requests/knowledge/update_knowledge/client/req');
vi.mock('@/api/requests/knowledge/read_event/client/req');
vi.mock('@/api/requests/knowledge/mark_viewed/client/req', () => ({ default: vi.fn(async () => undefined) }));
vi.mock('@/api/requests/knowledge/get_task_knowledge/client/req');
vi.mock('@/api/requests/knowledge/save_task_knowledge/client/req');
vi.mock('@/api/requests/knowledge/create_answer/client/req');
vi.mock('@/api/requests/knowledge/resolve_question/client/req');
vi.mock('@/api/requests/tenant/get_knowledge_settings/client/req');
vi.mock('@/api/requests/tenant/save_knowledge_settings/client/req');

const entry: Knowledge = { id: 1, project_id: 7, title: 'Оплата', description: 'Правила оплаты', created_by: 4, creator: { name: 'Мария Иванова', role: TenantRole.TEAM }, is_archived: false, viewed: false, task_ids: [2],
	questions: [{ id: 5, text: 'Какая валюта?', task_id: 2, created_by: 4, resolved: false, resolution_reason: null,
		accepted_answer_id: null, resolved_by: null, resolved_at: null,
		answers: [{ id: 8, text: 'Рубли', created_by: 1, created_at: '2026-11-30T00:00:00Z', is_client: true, client_name: 'Иван Иванов', client_job_title: 'Директор' }] }] };

function renderQuery(ui: React.ReactNode) {
	const client = new QueryClient({ defaultOptions: { queries: { retry: false }, mutations: { retry: false } } });
	return render(<QueryClientProvider client={client}>{ui}</QueryClientProvider>);
}

describe('project knowledge', () => {

	it('starts compact, shows its author and tasks, and marks a preview as viewed', async () => {
		vi.mocked(getKnowledge).mockResolvedValueOnce([entry]).mockResolvedValue([{ ...entry, viewed: true }]);
		renderQuery(<ProjectKnowledge projectId={7} userId={4} role={TenantRole.TEAM} />);
		expect(await screen.findByText('Добавил: Мария Иванова')).toBeVisible();
		expect(screen.queryByLabelText('Ответ')).not.toBeInTheDocument();
		expect(screen.getByRole('img', { name: 'Не просмотрено' })).toBeVisible();
		expect(screen.getByRole('link', { name: 'Задачи с этим знанием (1)' })).toHaveAttribute('href', '/tasks?ids=2');
		await userEvent.click(screen.getByRole('link', { name: 'Оплата Правила оплаты' }));
		await waitFor(() => expect(screen.getByRole('dialog')).toBeVisible());
		expect(markKnowledgeViewed).toHaveBeenCalledWith(7, 1);
		await waitFor(() => expect(screen.getByRole('img', { name: 'Просмотрено' })).toBeVisible());
		expect(screen.getByText('Рубли')).toBeVisible();
	});
	it('previews the accepted solution instead of an older or later unaccepted answer', () => {
		const question = { ...entry.questions[0], resolved: true, accepted_answer_id: 8, resolution_reason: 'Согласовано', resolved_at: '2026-11-30T10:00:00Z', answers: [...entry.questions[0].answers, { ...entry.questions[0].answers[0], id: 9, text: 'Не принято' }] };
		expect(knowledgePreview({ ...entry, questions: [question] })?.answer?.id).toBe(8);
		expect(knowledgePreview({ ...entry, questions: [] })).toBeUndefined();
	});

	it('lets the executor author edit knowledge using the task-style form', async () => {
		vi.mocked(getKnowledge).mockResolvedValue([entry]);
		vi.mocked(updateKnowledge).mockResolvedValue(undefined);
		renderQuery(<ProjectKnowledge projectId={7} userId={4} role={TenantRole.TEAM} />);
		await userEvent.click(await screen.findByRole('button', { name: 'Открыть' }));
		fireEvent.change(screen.getByLabelText('Название знания'), { target: { value: 'Обновлённая оплата' } });
		await userEvent.click(screen.getByRole('button', { name: 'Сохранить знание' }));
		await waitFor(() => expect(updateKnowledge).toHaveBeenCalledWith(7, 1, { title: 'Обновлённая оплата', description: 'Правила оплаты' }));
	});
	it.each(['knowledge_created', 'knowledge_updated', 'question_created', 'question_resolved'] as const)('shows and acknowledges a %s notification', async (kind) => {
		vi.mocked(readKnowledgeEvent).mockResolvedValue(undefined);
		renderQuery(<KnowledgeEventNotification item={{ id: 5, project_id: 7, knowledge_id: 1, knowledge_title: 'Оплата', kind, actor_name: 'Иван', executor_name: 'Мария', question_id: 5, created_at: '2026-11-30T12:00:00Z' }} onOpen={() => {}} />);
		expect(screen.getByText('Исполнитель: Мария')).toBeVisible();
		expect(screen.getByRole('link', { name: 'Оплата' })).toHaveAttribute('href', '/projects/7/knowledge#knowledge-1');
		await userEvent.click(screen.getByRole('button', { name: 'Прочитано' }));
		await waitFor(() => expect(readKnowledgeEvent).toHaveBeenCalledWith(5, expect.anything()));
	});

	it('shows summary as a form above questions and keeps non-author content read-only', async () => {
		vi.mocked(getKnowledge).mockResolvedValue([entry]);
		renderQuery(<ProjectKnowledge projectId={7} userId={5} role={TenantRole.TEAM} />);
		await userEvent.click(await screen.findByRole('button', { name: 'Открыть' }));
		expect(screen.getByLabelText('Общий разбор')).toHaveValue('Правила оплаты');
		expect(screen.getByLabelText('Общий разбор')).toBeDisabled();
		expect(screen.getByText('Вопросы и ответы')).toBeVisible();
		expect(screen.queryByRole('button', { name: 'Сохранить знание' })).not.toBeInTheDocument();
	});
	it('links the executor own tasks from the knowledge entry', async () => {
		vi.mocked(getOwnKnowledgeTasks).mockResolvedValue([{ id: 2, title: 'Моя задача', linked: true }]);
		vi.mocked(saveOwnKnowledgeTasks).mockResolvedValue(undefined);
		renderQuery(<KnowledgeTaskLinks projectId={7} knowledgeId={1} userId={4} />);
		await userEvent.click(await screen.findByRole('button', { name: 'Сохранить связи с задачами' }));
		await waitFor(() => expect(saveOwnKnowledgeTasks).toHaveBeenCalledWith(7, 1, [2]));
	});

	it('filters knowledge with answered but unresolved OWNER questions', async () => {
		const ownerEntry = { ...entry, title: 'Вопрос OWNER', questions: [{ ...entry.questions[0], created_by: 1 }] };
		const solvedEntry = { ...entry, id: 2, title: 'Решённое знание', questions: [{ ...entry.questions[0], resolved: true, accepted_answer_id: 8 }] };
		vi.mocked(getKnowledge).mockResolvedValue([ownerEntry, solvedEntry]);
		renderQuery(<ProjectKnowledge projectId={7} userId={1} role={TenantRole.OWNER} />);
		expect(await screen.findByText('Решённое знание')).toBeVisible();
		await userEvent.click(screen.getByRole('button', { name: 'Открытые' }));
		await waitFor(() => expect(screen.queryByText('Решённое знание')).not.toBeInTheDocument());
		expect(screen.getByText('Вопрос OWNER')).toBeVisible();
		expect(awaitsKnowledgeResolution(ownerEntry)).toBe(true);
		expect(awaitsKnowledgeResolution(solvedEntry)).toBe(false);
	});
	it('shows client attribution and lets the question author resolve with a reason', async () => {
		vi.mocked(getKnowledge).mockResolvedValue([entry]);
		vi.mocked(resolveQuestion).mockResolvedValue(undefined);
		renderQuery(<ProjectKnowledge projectId={7} userId={4} role={TenantRole.TEAM} taskId={2} />);
		await userEvent.click(await screen.findByRole('button', { name: 'Открыть' }));
		expect(await screen.findByText('Иван Иванов — Директор')).toBeVisible();
		expect(screen.getByText('client')).toBeVisible();
		fireEvent.change(screen.getByLabelText('Причина закрытия (обязательна без принятого ответа)'), { target: { value: 'Уточнили на встрече' } });
		await userEvent.click(screen.getByRole('button', { name: 'Зарезолвить вопрос' }));
		await waitFor(() => expect(resolveQuestion).toHaveBeenCalledWith(7, 5, { reason: 'Уточнили на встрече', accepted_answer_id: undefined }));
	});
	it('client accounts can answer but cannot create knowledge or resolve questions', async () => {
		vi.mocked(getKnowledge).mockResolvedValue([entry]);
		renderQuery(<ProjectKnowledge projectId={7} userId={2} role={TenantRole.CLIENT} />);
		await userEvent.click(await screen.findByRole('button', { name: 'Открыть' }));
		expect(await screen.findByText('Какая валюта?')).toBeVisible();
		expect(screen.getByRole('button', { name: 'Добавить ответ' })).toBeEnabled();
		expect(screen.queryByRole('button', { name: 'Добавить знание' })).not.toBeInTheDocument();
		expect(screen.queryByRole('button', { name: 'Зарезолвить вопрос' })).not.toBeInTheDocument();
	});
	it('keeps a failed answer draft and sends external client identity', async () => {
		vi.mocked(getKnowledge).mockResolvedValue([entry]);
		vi.mocked(createAnswer).mockRejectedValue(new Error('Не удалось сохранить ответ'));
		renderQuery(<ProjectKnowledge projectId={7} userId={4} role={TenantRole.TEAM} />);
		await userEvent.click(await screen.findByRole('button', { name: 'Открыть' }));
		const answer = await screen.findByLabelText('Ответ');
		fireEvent.change(answer, { target: { value: 'В рублях' } });
		await userEvent.click(screen.getByText('Ответ получен от клиента (client)'));
		fireEvent.change(screen.getByLabelText('ФИО клиента'), { target: { value: 'Анна Петрова' } });
		fireEvent.change(screen.getByLabelText('Должность клиента (необязательно)'), { target: { value: 'Бухгалтер' } });
		await userEvent.click(screen.getByRole('button', { name: 'Добавить ответ' }));
		expect(await screen.findByText('Не удалось сохранить ответ')).toBeVisible();
		expect(answer).toHaveValue('В рублях');
		expect(createAnswer).toHaveBeenCalledWith(7, 5, { text: 'В рублях', is_client: true, client_name: 'Анна Петрова', client_job_title: 'Бухгалтер' });
	});
	it('saves an executor selection and opens knowledge information in a modal', async () => {
		vi.mocked(getKnowledge).mockResolvedValue([entry]);
		vi.mocked(getTaskKnowledge).mockResolvedValue({ knowledge_ids: [1] });
		vi.mocked(saveTaskKnowledge).mockResolvedValue(undefined);
		renderQuery(<TaskKnowledgeSelection projectId={7} taskId={2} scope="tenant:4" />);
		await userEvent.click(await screen.findByRole('button', { name: 'Сохранить недостающие знания' }));
		await waitFor(() => expect(saveTaskKnowledge).toHaveBeenCalledWith(2, [1]));
		await userEvent.click(screen.getByRole('link', { name: 'Открыть знание: Оплата' }));
		await waitFor(() => expect(screen.getByRole('dialog')).toBeVisible());
		expect(screen.getByText('Правила оплаты')).toBeVisible();
		expect(screen.getByText('Рубли')).toBeVisible();
	});
	it('shows real project task needs and updates their status', async () => {
		vi.mocked(getKnowledge).mockResolvedValue([]);
		vi.mocked(getProjectKnowledgeNeeds).mockResolvedValue([{ user_id: 4, task_id: 2, task_title: 'Настроить SSO', knowledge_id: 1, knowledge_title: 'Настройка SSO', status: 'open' }]);
		vi.mocked(updateProjectKnowledgeNeed).mockResolvedValue(undefined);
		renderQuery(<ProjectKnowledge projectId={7} userId={1} role={TenantRole.OWNER} />);
		expect(await screen.findByText('Настройка SSO')).toBeVisible();
		expect(screen.queryByText('Открыта')).not.toBeInTheDocument();
		expect(screen.getByRole('link', { name: '#2 · Настроить SSO' })).toHaveAttribute('href', '/task/2');
		expect(screen.getByRole('link', { name: 'Настройка SSO' })).toHaveAttribute('href', '/projects/7/knowledge/1');
		await userEvent.click(screen.getByRole('button', { name: 'Закрыть' }));
		await waitFor(() => expect(updateProjectKnowledgeNeed).toHaveBeenCalledWith(7, 2, 1, 'satisfied', 4));
	});
	it('shows project activity with a link to the affected knowledge', async () => {
		vi.mocked(getKnowledge).mockResolvedValue([]);
		vi.mocked(getKnowledgeActivity).mockResolvedValue([{ id: 8, project_id: 7, knowledge_id: 1, knowledge_title: 'Оплата', kind: 'answer_created', actor_name: 'Мария', entity_title: 'В рублях', question_id: 5, task_id: 2, created_at: '2026-12-05T10:00:00Z' }]);
		renderQuery(<ProjectKnowledge projectId={7} userId={4} role={TenantRole.TEAM} />);
		expect(await screen.findByText('добавил ответ')).toBeVisible();
		expect(screen.getByRole('link', { name: '«В рублях»' })).toHaveAttribute('href', '/projects/7/knowledge/1#question-5');
	});
	it('saves a tenant-specific high risk threshold', async () => {
		vi.mocked(getKnowledgeSettings).mockResolvedValue({ knowledge_risk_threshold: 3, timezone: 'Europe/Moscow' });
		vi.mocked(saveKnowledgeSettings).mockResolvedValue(undefined);
		renderQuery(<KnowledgeSettings />);
		fireEvent.change(await screen.findByRole('spinbutton'), { target: { value: '5' } });
		fireEvent.change(screen.getByPlaceholderText('Europe/Moscow'), { target: { value: 'Asia/Yekaterinburg' } });
		await userEvent.click(screen.getByRole('button', { name: 'Сохранить настройки' }));
		await waitFor(() => expect(saveKnowledgeSettings).toHaveBeenCalledWith({ knowledge_risk_threshold: 5, timezone: 'Asia/Yekaterinburg' }, expect.anything()));
	});
	it('shows separate data shortage and high-risk marks on project task lists', () => {
		render(<ProjectTaskList tasks={[{ id: 2, title: 'Оплатить', status: 'OPEN', missing_knowledge_count: 4, knowledge_high_risk: true }]} />);
		expect(screen.getByText('Недостаток данных: 4')).toBeVisible();
		expect(screen.getByText('Высокий риск: недостаток данных (4)')).toBeVisible();
	});
	it('names the executor in the owner notification and links to resolution', () => {
		render(<KnowledgeNotification item={{ task_id: 2, task_title: 'Оплатить', project_id: 7, executor_id: 4, executor_name: 'Мария', knowledge: [{ id: 1, title: 'Оплата' }] }} onOpen={() => {}} />);
		expect(screen.getByText('Исполнитель: Мария')).toBeVisible();
		expect(screen.getByRole('link', { name: 'Ответить на вопросы и зарезолвить знания' })).toHaveAttribute('href', '/projects/7/knowledge?task=2');
	});
});
