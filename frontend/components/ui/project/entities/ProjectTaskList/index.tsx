import styles from './ProjectTaskList.module.css';
import Link from 'next/link';
import { Empty, Listy, Tag } from 'antd';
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
				<div className={styles.row}>
					<Link href={`/task/${task.id}`}>{task.title}</Link>
					{(task.missing_knowledge_count ?? 0) > 0 && <Tag color="orange">Недостаток данных: {task.missing_knowledge_count}</Tag>}
					{task.knowledge_high_risk && <Tag color="error">Высокий риск: недостаток данных ({task.missing_knowledge_count})</Tag>}
					<Tag color={colors[task.status]}>
						{labels[task.status] ?? task.status}
					</Tag>
				</div>
			)}
		/>
	);
}
