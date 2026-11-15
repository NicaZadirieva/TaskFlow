'use client';
import styles from './index.module.css';
import {
	Button,
	Card,
	Descriptions,
	Form,
	InputNumber,
	Typography,
	message
} from 'antd';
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
			messageApi.success('Бюджет и план часов сохранены');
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
				<Card title="Бюджет и план часов">
					<Form
						layout="vertical"
						disabled={saving}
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
						<Form.Item
							label="Плановое количество часов"
							name="budget_hours"
							extra="Общий план по проекту для всех специалистов"
						>
							<InputNumber
								min={0}
								max={99999999.99}
								precision={2}
								className={styles.fullWidth}
							/>
						</Form.Item>
						<Button type="primary" htmlType="submit" loading={saving}>
							Сохранить бюджет и часы
						</Button>{' '}
						<Button disabled={saving} onClick={() => setEditing(false)}>
							Отмена
						</Button>
					</Form>
				</Card>
			) : (
				<Card
					title="Бюджет и план часов"
					extra={<Button onClick={() => setEditing(true)}>Изменить</Button>}
				>
					<Descriptions
						column={{ xs: 1, sm: 2 }}
						items={[
							{
								key: 'budget',
								label: 'Бюджет',
								children:
									project.budget == null
										? 'Не указан'
										: `${Number(project.budget).toLocaleString('ru-RU')} ₽`
							},
							{
								key: 'hours',
								label: 'План часов',
								children:
									project.budget_hours == null
										? 'Не указан'
										: `${Number(project.budget_hours).toLocaleString('ru-RU')} ч`
							}
						]}
					/>
					<Typography.Paragraph type="secondary">
						Бюджет и часы — общий план проекта. Почасовые ставки специалистов
						задаются ниже вместе с их ролями.
					</Typography.Paragraph>
				</Card>
			)}
		</>
	);
}
