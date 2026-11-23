import type { TaskWithoutAssignees } from '@/utils/types';
import ShowMetrics from '../ShowMetrics';

/** Show the reference hours and budget from the current task form. */
export default function TaskReferenceMetrics({
	task,
	overdueDays
}: {
	task: TaskWithoutAssignees;
	overdueDays: number;
}) {
	return (
		<ShowMetrics
			due_date={task.due_date?.toLocaleDateString('ru-RU')}
			overdueDays={overdueDays}
			actualBudget={task.budget.fact ?? 0}
			estimatedBudget={task.budget.planned ?? 0}
			actualHours={task.hours.fact ?? 0}
			estimatedHours={task.hours.planned ?? 0}
		/>
	);
}
