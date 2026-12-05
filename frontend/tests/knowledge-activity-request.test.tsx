import { afterEach, describe, expect, it, vi } from 'vitest';
import getKnowledgeEvents from '@/api/requests/knowledge/get_events/client/req';
import getKnowledgeActivity from '@/api/requests/knowledge/get_activity/client/req';

vi.mock('@/utils/getBackendUrl', () => ({ default: () => '/api/backend' }));
vi.mock('@/api/requests/knowledge/get_events/client/req', () => ({ default: vi.fn() }));

afterEach(() => {
	vi.unstubAllGlobals();
});

describe('project knowledge activity request', () => {
	it('uses the project activity endpoint', async () => {
		const activities = [{ id: 3, project_id: 7, knowledge_id: 2, knowledge_title: 'Оплата', kind: 'knowledge_created', actor_name: 'Мария', entity_title: null, question_id: null, task_id: null, created_at: '2026-12-05T10:00:00Z' }];
		vi.stubGlobal('fetch', vi.fn(async () => Response.json(activities)));
		await expect(getKnowledgeActivity(7)).resolves.toEqual(activities);
		expect(fetch).toHaveBeenCalledWith('/api/backend/project/7/knowledge/activity', { credentials: 'include' });
	});

	it('falls back to project-scoped unread events when the backend returns 405', async () => {
		vi.stubGlobal('fetch', vi.fn(async () => new Response(null, { status: 405 })));
		vi.mocked(getKnowledgeEvents).mockResolvedValue([
			{ id: 4, project_id: 7, knowledge_id: 2, knowledge_title: 'Оплата', kind: 'question_created', actor_name: 'Мария', executor_name: null, question_id: 8, created_at: '2026-12-05T10:00:00Z' },
			{ id: 5, project_id: 9, knowledge_id: 3, knowledge_title: 'Другой проект', kind: 'knowledge_created', actor_name: 'Иван', executor_name: null, question_id: null, created_at: '2026-12-05T10:01:00Z' }
		]);
		await expect(getKnowledgeActivity(7)).resolves.toEqual([
			{ id: 4, project_id: 7, knowledge_id: 2, knowledge_title: 'Оплата', kind: 'question_created', actor_name: 'Мария', entity_title: null, question_id: 8, task_id: null, created_at: '2026-12-05T10:00:00Z' }
		]);
		expect(getKnowledgeEvents).toHaveBeenCalledOnce();
	});
});
