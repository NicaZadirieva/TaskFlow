import type { ProjectSummary } from './types';

const projects: ProjectSummary[] = [
	{
		id: 1,
		name: 'Разработка приложения',
		budget: 180000,
		budget_hours: 120,
		deadline: null,
		progress: 50,
		preliminary_estimate: '160000.00',
		tasks: [
			{ id: 1, title: 'Добавить экспорт отчёта в CSV', status: 'DONE' },
			{ id: 2, title: 'Рефакторинг модуля авторизации', status: 'IN_PROGRESS' }
		]
	}
];

export default async function getProjectMock(): Promise<ProjectSummary[]> {
	return projects;
}
