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
						children: task.project_id ?? 'Без проекта'
					},
					{ key: 'author', label: 'ID автора', children: task.created_by },
					{
						key: 'created',
						label: 'Создана',
						children: task.created_at.toLocaleString('ru-RU')
					},
					{
						key: 'updated',
						label: 'Обновлена',
						children: task.updated_at?.toLocaleString('ru-RU') ?? '—'
					},
					{ key: 'version', label: 'Версия', children: version }
				]}
			/>
		</details>
	);
}
