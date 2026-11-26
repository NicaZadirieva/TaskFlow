'use client';

import { Button, Space, message } from 'antd';
import { useState } from 'react';
import { Task } from '@/entities/task.interface';
import { downloadTaskExport, TaskExportFormat } from '@/utils/taskExport';

/** Downloads a server-generated export using the task view's filters and pagination. */
export default function TaskExport({
	tasks,
	search
}: {
	tasks: Task[];
	search: string;
}) {
	const [loading, setLoading] = useState<TaskExportFormat | null>(null);
	const [messageApi, contextHolder] = message.useMessage();
	async function download(format: TaskExportFormat) {
		setLoading(format);
		try {
			await downloadTaskExport(search, format);
		} catch (error) {
			messageApi.error(
				error instanceof Error ? error.message : 'Не удалось скачать файл'
			);
		} finally {
			setLoading(null);
		}
	}
	return (
		<Space wrap size={6}>
			{contextHolder}
			<Button
				size="small"
				loading={loading === 'csv'}
				disabled={tasks.length === 0 || loading !== null}
				onClick={() => download('csv')}
			>
				Экспорт CSV
			</Button>
			<Button
				size="small"
				loading={loading === 'excel'}
				disabled={tasks.length === 0 || loading !== null}
				onClick={() => download('excel')}
			>
				Экспорт Excel
			</Button>
			<span>Текущая страница: {tasks.length} задач</span>
		</Space>
	);
}
