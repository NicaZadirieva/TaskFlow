import { Descriptions } from 'antd';
import type { Task } from '@/entities/task.interface';
import styles from './TaskDetails.module.css';

/** Show persisted task metadata and the current save version. */
export default function TaskDetails({
	task,
	version
}: {
	task: Task;
	version?: number;
}) {
	return (
		<details className={styles.details}>
			<summary>Сведения о задаче</summary>
			<Descriptions
				items={[
					{ key: 'id', label: 'ID задачи', children: task.id },
					{
						key: 'project',
						label: 'ID проекта',
						children: task.projectId ?? 'Без проекта'
					},
					{ key: 'author', label: 'ID автора', children: task.createdBy },
					{
						key: 'created',
						label: 'Создана',
						children: task.createdAt.toLocaleString('ru-RU')
					},
					{
						key: 'updated',
						label: 'Обновлена',
						children: task.updatedAt?.toLocaleString('ru-RU') ?? '—'
					},
					{ key: 'version', label: 'Версия', children: version }
				]}
			/>
		</details>
	);
}
