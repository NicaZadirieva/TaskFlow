'use client';

import { Button, Flex, Select, message } from 'antd';
import { useRouter } from 'next/navigation';
import { useState } from 'react';
import styles from './index.module.css';
import updateTaskProject from '@/api/requests/task/update_project/client/req';

export default function TaskProjectEditor({
	taskId,
	projectId,
	options
}: {
	taskId: number;
	projectId?: number;
	options: { value: number; label: string }[];
}) {
	const [value, setValue] = useState<number | null>(projectId ?? null);
	const [saving, setSaving] = useState(false);
	const [messageApi, contextHolder] = message.useMessage();
	const router = useRouter();
	const save = async () => {
		setSaving(true);
		try {
			await updateTaskProject(taskId, value);
			messageApi.success('Проект задачи сохранён');
			router.refresh();
		} catch (error) {
			messageApi.error(
				error instanceof Error ? error.message : 'Не удалось сохранить проект'
			);
		} finally {
			setSaving(false);
		}
	};
	return (
		<Flex align="center" gap="small" wrap="wrap">
			{contextHolder}

			<Select
				aria-label="Проект задачи"
				className={styles.select}
				disabled={saving}
				value={value ?? undefined}
				onChange={(next) => setValue(next ?? null)}
				options={options}
				allowClear
				showSearch={{ optionFilterProp: 'label' }}

				placeholder="Без проекта"
			/>

			<Button
				type="text"
				onClick={save}
				loading={saving}
				disabled={value === (projectId ?? null)}
			>
				Сохранить проект
			</Button>
		</Flex>
	);
}
