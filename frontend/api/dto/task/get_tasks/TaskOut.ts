import { Priority, TaskStatus } from '@/api/types/task.types';
import { ExecutorShortOut } from './ExecutorShortOut';
import TagShortOut from './TagShortOut';
import ITaskNote from '@/api/types/note.types';

// Если Decimal приходит как строка — типичный вариант для Pydantic v2 JSON.
type DecimalString = string;

// datetime в JSON обычно приходит ISO-строкой.
type ISODateTimeString = string;

export interface TaskOut {
	missing_knowledge_count?: number;
	knowledge_high_risk?: boolean;
	id: number;
	estimation_failed?: boolean;
	version?: number;
	tenant_id: number;
	project_id?: number | null;

	title: string;
	description?: string | null;

	status: TaskStatus;
	priority: Priority;

	due_date?: ISODateTimeString | null;
	created_at: ISODateTimeString;
	updated_at?: ISODateTimeString | null;
	created_by: number;

	estimated_budget?: DecimalString | null;
	actual_budget?: DecimalString | null;
	estimated_hours?: DecimalString | null;
	actual_hours?: DecimalString | null;

	note?: ITaskNote | null;
	task_images?: string[] | null;

	tags: TagShortOut[];
	executors: ExecutorShortOut[];
	overdue_days: number;

	executors_estimated_hours?: string | null;
	executors_actual_hours?: string | null;
	executors_estimated_budget?: string | null;
	executors_actual_budget?: string | null;
}
