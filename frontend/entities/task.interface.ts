import { Executor } from './executor.interface';
import { GithubLabel } from './githubLabel.interface';

// TODO: добавить OPEN в backend
export type Status = 'OPEN' | 'BACKLOG' | 'IN_PROGRESS' | 'DONE';

export type Priority = 'low' | 'high' | 'medium' | 'critical';

export interface Task {
	missingKnowledgeCount?: number;
	knowledgeHighRisk?: boolean;
	id: number;
	estimationFailed?: boolean;
	projectId?: number;
	title: string;
	status: Status;
	description?: string;
	hours: { fact?: number; planned?: number };
	budget: { fact?: number; planned?: number };
	dueDate: Date;
	overdueDays: number;
	note?: { kind: 'danger' | 'info'; label: string; text: string };
	assignees: Executor[];
	tags?: GithubLabel[];
	priority: Priority;
	createdBy: number;
	createdAt: Date;
	updatedAt?: Date;
	taskImages?: string[];
	version?: number;

	executorsHours: { fact?: number; planned?: number };
	executorsBudget: { fact?: number; planned?: number };
}
