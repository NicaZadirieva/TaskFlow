import type { TaskWithoutAssignees } from '@/utils/types';
import ShowMetrics from '../ShowMetrics';
import type { Executor } from '@/entities/executor.interface';

/** Sum assignment hours and their captured rates for the planning preview. */
export default function TaskAssigneeMetrics({
	task,
	assignees,
	overdueDays
}: {
	task: TaskWithoutAssignees;
	assignees: Executor[];
	overdueDays: number;
}) {
	const totals = assignees.reduce(
		(sum, assignee) => ({
			actualBudget:
				sum.actualBudget + (assignee.hourly_rate ?? 0) * (assignee.hours ?? 0),
			estimatedBudget:
				sum.estimatedBudget +
				(assignee.hourly_rate ?? 0) * (assignee.planned ?? 0),
			actualHours: sum.actualHours + (assignee.hours ?? 0),
			estimatedHours: sum.estimatedHours + (assignee.planned ?? 0)
		}),
		{ actualBudget: 0, estimatedBudget: 0, actualHours: 0, estimatedHours: 0 }
	);
	return (
		<ShowMetrics
			due_date={task.due_date?.toLocaleDateString('ru-RU')}
			overdueDays={overdueDays}
			{...totals}
		/>
	);
}
