'use client';

import { Button, Space, message } from 'antd';
import { useState } from 'react';
import { downloadProjectAssignmentExport } from '@/utils/projectAssignmentExport';
import type { TaskExportFormat } from '@/utils/taskExport';

/** Downloads the project's complete accessible assignment history in CSV or Excel. */
export default function ProjectAssignmentExport({ projectId }: { projectId: number }) {
	const [loading, setLoading] = useState<TaskExportFormat | null>(null);
	const [messageApi, contextHolder] = message.useMessage();
	async function download(format: TaskExportFormat) {
		setLoading(format);
		try {
			await downloadProjectAssignmentExport(projectId, format);
		} catch (error) {
			messageApi.error(error instanceof Error ? error.message : 'Не удалось скачать файл');
		} finally {
			setLoading(null);
		}
	}
	return <Space wrap>
		{contextHolder}
		<span>История назначений проекта</span>
		<Button loading={loading === 'csv'} disabled={loading !== null} onClick={() => download('csv')}>Экспорт CSV</Button>
		<Button loading={loading === 'excel'} disabled={loading !== null} onClick={() => download('excel')}>Экспорт Excel</Button>
	</Space>;
}
