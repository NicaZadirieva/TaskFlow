import { Executor } from './executor.interface';
import { GithubLabel } from './githubLabel.interface';

// TODO: добавить OPEN в backend
export type Status = 'OPEN' | 'BACKLOG' | 'IN_PROGRESS' | 'DONE';

export type Priority = 'low' | 'high' | 'medium' | 'critical';

export interface Task {
	id: number;
	estimation_failed?: boolean;
	project_id?: number;
	title: string;
	status: Status;
	description?: string;
	hours: { fact?: number; planned?: number };
	budget: { fact?: number; planned?: number };
	due_date: Date;
	overdueDays: number;
	note?: { kind: 'danger' | 'info'; label: string; text: string };
	assignees: Executor[];
	tags?: GithubLabel[];
	priority: Priority;
	created_by: number;
	created_at: Date;
	updated_at?: Date;
	task_images?: string[];
	version?: number;

	executorsHours: { fact?: number; planned?: number };
	executorsBudget: { fact?: number; planned?: number };
}
