import { Executor } from '@/entities/executor.interface';

export const assignee: Executor = {
	id: 1,
	userName: 'Иван',
	login: 'ivan',
	email: 'ivan@example.com',
	userId: 42,
	taskId: 100,
	tenantId: 7,
	roleInTask: 'EXECUTOR',
	assignedAt: new Date('2026-09-18T10:00:00Z'),
	isActive: true,
	hours: 8,
	planned: 40
};

export const reviewer: Executor = {
	id: 2,
	userId: 43,
	userName: 'Василиса',
	login: 'vasilisa',
	email: 'vasilisa@example.com',
	taskId: 100,
	tenantId: 7,
	roleInTask: 'REVIEWER',
	assignedAt: new Date('2026-09-18T11:30:00Z'),
	isActive: true,
	hours: 2,
	planned: 4
};
