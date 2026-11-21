import type { Priority, Status } from '@/entities/task.interface';

export type TaskDeadline =
	'overdue' | 'today' | 'this_week' | 'next_week' | 'done';

export type TaskSortBy = 'created_at' | 'due_date' | 'priority';
export type TaskSortOrder = 'asc' | 'desc';

export interface TaskFilters {
	ids?: number[];
	q: string;
	tag_ids: number[];
	user_ids: number[];
	priority: Priority[];
	status: Status[];
	deadline: TaskDeadline[];

	sort_by: TaskSortBy;
	sort_order: TaskSortOrder;

	offset: number;
	limit: number;
}

export const TASK_PRIORITIES: readonly Priority[] = [
	'low',
	'medium',
	'high',
	'critical'
] as const;

export const TASK_STATUSES: readonly Status[] = [
	'IN_PROGRESS',
	'DONE',
	'BACKLOG',
	'OPEN'
] as const;

export const TASK_DEADLINES: readonly TaskDeadline[] = [
	'overdue',
	'today',
	'this_week',
	'next_week',
	'done'
] as const;

export const TASK_SORT_BYS: readonly TaskSortBy[] = [
	'created_at',
	'due_date',
	'priority'
] as const;

export const TASK_SORT_ORDERS: readonly TaskSortOrder[] = [
	'asc',
	'desc'
] as const;

export const DEFAULT_FILTERS: TaskFilters = {
	q: '',
	tag_ids: [],
	user_ids: [],
	priority: [],
	status: [],
	deadline: [],
	sort_by: 'created_at',
	sort_order: 'desc',
	offset: 0,
	limit: 100
};
