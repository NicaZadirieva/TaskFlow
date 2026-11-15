import Link from 'next/link';
import { Empty, List, Tag } from 'antd';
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
	return (
		<List
			size="small"
			dataSource={limit ? tasks.slice(0, limit) : tasks}
			locale={{
				emptyText: (
					<Empty image={Empty.PRESENTED_IMAGE_SIMPLE} description="Нет задач" />
				)
			}}
			renderItem={(task) => (
				<List.Item
					extra={
						<Tag color={colors[task.status]}>
							{labels[task.status] ?? task.status}
						</Tag>
					}
				>
					<Link href={`/task/${task.id}`}>{task.title}</Link>
				</List.Item>
			)}
		/>
	);
}
