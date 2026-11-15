'use client';
import styles from './index.module.css';
import { Button, Card, Form, InputNumber, message } from 'antd';
import { useRouter } from 'next/navigation';
import { useState } from 'react';
import type { ProjectSummary } from '@/api/requests/project/get_project/types';
import updateProjectBudget from '@/api/requests/project/update_budget/client/req';
import type { UpdateProjectBudgetRequest } from '@/api/requests/project/update_budget/types';

export default function ProjectBudgetEditor({
	project
}: {
	project: ProjectSummary;
}) {
	const [editing, setEditing] = useState(false);
	const [saving, setSaving] = useState(false);
	const [messageApi, contextHolder] = message.useMessage();
	const router = useRouter();
	const submit = async (values: UpdateProjectBudgetRequest) => {
		setSaving(true);
		try {
			await updateProjectBudget(project.id, values);
			setEditing(false);
			router.refresh();
		} catch {
			messageApi.error('Не удалось сохранить бюджет проекта');
		} finally {
			setSaving(false);
		}
	};
	return (
		<>
			{contextHolder}
			{editing ? (
				<Card title="Редактирование бюджета и часов">
					<Form
						layout="vertical"
						initialValues={{
							budget: project.budget == null ? null : Number(project.budget),
							budget_hours:
								project.budget_hours == null
									? null
									: Number(project.budget_hours)
						}}
						onFinish={submit}
					>
						<Form.Item label="Бюджет, ₽" name="budget">
							<InputNumber
								min={0}
								max={99999999.99}
								precision={2}
								className={styles.fullWidth}
							/>
						</Form.Item>
						<Form.Item label="Часы работ" name="budget_hours">
							<InputNumber
								min={0}
								max={99999999.99}
								precision={2}
								className={styles.fullWidth}
							/>
						</Form.Item>
						<Button type="primary" htmlType="submit" loading={saving}>
							Сохранить
						</Button>{' '}
						<Button onClick={() => setEditing(false)}>Отмена</Button>
					</Form>
				</Card>
			) : (
				<Button onClick={() => setEditing(true)}>Изменить бюджет и часы</Button>
			)}
		</>
	);
}
