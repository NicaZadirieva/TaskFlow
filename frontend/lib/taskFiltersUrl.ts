import { Priority, TaskStatus } from '@/api/types/task.types';
import {
	DEFAULT_FILTERS,
	TASK_DEADLINES,
	TASK_PRIORITIES,
	TASK_SORT_BYS,
	TASK_SORT_ORDERS,
	TASK_STATUSES,
	TaskDeadline,
	TaskFilters,
	TaskSortBy,
	TaskSortOrder
} from './taskFilters';

function parseIntSafe(value: string | null, fallback: number): number {
	if (value === null) {
		return fallback;
	}
	const n = Number.parseInt(value, 10);
	return Number.isFinite(n) && n >= 0 ? n : fallback;
}

function pickEnum<T extends string>(
	value: string | null,
	allowed: readonly T[],
	fallback: T
): T {
	if (value !== null && (allowed as readonly string[]).includes(value)) {
		return value as T;
	}
	return fallback;
}

function pickEnumList<T extends string>(
	values: string[],
	allowed: readonly T[]
): T[] {
	const set = new Set<string>(allowed);
	// preserve order/dedup
	return Array.from(new Set(values.filter((v) => set.has(v)))) as T[];
}

/** Parses URL filters, normalizing search and bounding pagination to API limits. */
export function parseFilters(params: URLSearchParams): TaskFilters {
	const status = pickEnumList<TaskStatus>(
		params.getAll('status'),
		TASK_STATUSES
	);
	const priority = pickEnumList<Priority>(
		params.getAll('priority'),
		TASK_PRIORITIES
	);
	const tags = Array.from(new Set(params.getAll('tag'))).map(Number);
	const deadline = pickEnumList<TaskDeadline>(
		params.getAll('deadline'),
		TASK_DEADLINES
	);
	const users = Array.from(new Set(params.getAll('user'))).map(Number);
	return {
		...(params.has('ids')
			? {
				ids: params.get('ids')!.split(',').map(Number)
					.filter((id) => Number.isSafeInteger(id) && id > 0)
			}
			: {}),
		q: params.get('q')?.trim() ?? DEFAULT_FILTERS.q,
		status: status.length > 0 ? status : DEFAULT_FILTERS.status,
		priority: priority.length > 0 ? priority : DEFAULT_FILTERS.priority,
		tag_ids: tags.length > 0 ? tags : DEFAULT_FILTERS.tag_ids,
		user_ids: users.length > 0 ? users : DEFAULT_FILTERS.user_ids,
		deadline,
		sort_by: pickEnum<TaskSortBy>(
			params.get('sortBy'),
			TASK_SORT_BYS,
			DEFAULT_FILTERS.sort_by
		),
		sort_order: pickEnum<TaskSortOrder>(
			params.get('sortOrder'),
			TASK_SORT_ORDERS,
			DEFAULT_FILTERS.sort_order
		),
		offset: parseIntSafe(params.get('offset'), DEFAULT_FILTERS.offset),
		limit: Math.min(
			500,
			parseIntSafe(params.get('limit'), DEFAULT_FILTERS.limit) ||
				DEFAULT_FILTERS.limit
		)
	};
}

/** Serializes task filters for shareable page URLs, omitting default values. */
export function filtersToSearchParams(filters: TaskFilters): URLSearchParams {
	const params = new URLSearchParams();

	if (filters.ids !== undefined) {
		params.set('ids', filters.ids.join(',') || '0');
		params.set('limit', String(filters.limit));
		params.set('offset', String(filters.offset));
		params.set('sortBy', filters.sort_by);
		params.set('sortOrder', filters.sort_order);
		return params;
	}

	if (filters.q.trim()) {
		params.set('q', filters.q.trim());
	}

	for (const s of filters.status) {
		params.append('status', s);
	}
	for (const p of filters.priority) {
		params.append('priority', p);
	}

	for (const t of filters.tag_ids) {
		params.append('tag', t.toString());
	}

	for (const u of filters.user_ids) {
		params.append('user', u.toString());
	}

	for (const d of filters.deadline) {
		params.append('deadline', d);
	}

	if (filters.sort_by !== DEFAULT_FILTERS.sort_by) {
		params.set('sortBy', filters.sort_by);
	}
	if (filters.sort_order !== DEFAULT_FILTERS.sort_order) {
		params.set('sortOrder', filters.sort_order);
	}
	if (filters.offset > 0) {
		params.set('offset', String(filters.offset));
	}
	if (filters.limit !== DEFAULT_FILTERS.limit) {
		params.set('limit', String(filters.limit));
	}

	return params;
}
