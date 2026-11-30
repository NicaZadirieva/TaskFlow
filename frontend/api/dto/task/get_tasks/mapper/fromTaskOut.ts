import { Priority } from '@/api/types/task.types';
import { Task, Status } from '@/entities/task.interface';

import { TaskOut } from '@/api/dto/task/get_tasks/TaskOut';
import { fromExecutorOut } from './fromExecutorOut';
import { fromNoteOut } from './fromNoteOut';
import toNum from '@/utils/toNum';

export function fromTaskOut(src: TaskOut): Task {
	return {
		id: src.id,
		missingKnowledgeCount: src.missing_knowledge_count ?? 0,
		knowledgeHighRisk: src.knowledge_high_risk ?? false,
		estimationFailed: src.estimation_failed ?? false,
		version: src.version,
		projectId: src.project_id ?? undefined,
		title: src.title,
		status: src.status as Status,
		description: src.description ?? undefined,

		hours: {
			fact: toNum(src.actual_hours),
			planned: toNum(src.estimated_hours)
		},
		budget: {
			fact: toNum(src.actual_budget),
			planned: toNum(src.estimated_budget)
		},
		dueDate: src.due_date ? new Date(src.due_date) : new Date(0),
		overdueDays: src.overdue_days ?? 0,
		note: src.note ? fromNoteOut(src.note) : undefined,
		assignees: (src.executors ?? []).map((executor) => ({
			...fromExecutorOut(executor),
			taskId: src.id
		})),
		tags: src.tags,
		priority: src.priority as Priority,
		createdBy: src.created_by,
		createdAt: new Date(src.created_at),
		updatedAt: src.updated_at ? new Date(src.updated_at) : undefined,
		taskImages: src.task_images ?? undefined,

		executorsHours: {
			fact: toNum(src.executors_actual_hours),
			planned: toNum(src.executors_estimated_hours)
		},
		executorsBudget: {
			fact: toNum(src.executors_actual_budget),
			planned: toNum(src.executors_estimated_budget)
		}
	};
}
