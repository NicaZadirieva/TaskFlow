import type { TaskStatistics } from './types';

/** Returns demo statistics without contacting the backend. */
export default async function getTaskStatisticsMock(): Promise<TaskStatistics> {
	return { urgent_task_ids: [1, 2, 3], overdue_task_ids: [1, 2], urgent_tasks: 3, overdue_tasks: 2, estimated_budget: '150000', actual_budget: '97500', estimated_hours: '100', actual_hours: '65' };
}
