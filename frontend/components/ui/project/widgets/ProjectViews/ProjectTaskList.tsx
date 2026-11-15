import Link from 'next/link';
import { Empty, List, Listy, Tag } from 'antd';
import type { ProjectSummary } from '@/api/requests/project/get_project/types';

const labels: Record<string, string> = {
	OPEN: 'Открыта',
	BACKLOG: 'В очереди',
	IN_PROGRESS: 'В работе',
	DONE: 'Готово'
};
const colors: Record<string, string> = {
	OPEN: 'blue',
	BACKLOG: 'default',
	IN_PROGRESS: 'processing',
	DONE: 'success'
};

export default function ProjectTaskList({
	tasks,
	limit
}: {
	tasks: ProjectSummary['tasks'];
	limit?: number;
}) {
	const displayTasks = limit ? tasks.slice(0, limit) : tasks;

	return displayTasks.length === 0 ? (
		<Empty image={Empty.PRESENTED_IMAGE_SIMPLE} description="Нет задач" />
	) : (
		<Listy
			items={displayTasks}
			rowKey="id"
			itemRender={(task) => (
				<div
					style={{
						display: 'flex',
						justifyContent: 'space-between',
						alignItems: 'center'
					}}
				>
					<Link href={`/task/${task.id}`}>{task.title}</Link>
					<Tag color={colors[task.status]}>
						{labels[task.status] ?? task.status}
					</Tag>
				</div>
			)}
		/>
	);
}
