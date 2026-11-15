'use client';

import styles from './index.module.css';
import {
	Button,
	Card,
	Form,
	Input,
	InputNumber,
	Select,
	Space,
	message
} from 'antd';
import { useQuery } from '@tanstack/react-query';
import { useState } from 'react';
import getClientUsersReq from '@/api/requests/user/get_users/client/get_users.req';
import { getProjectRates } from '@/api/requests/project/get_rates/client/req';
import { saveProjectRates } from '@/api/requests/project/save_rates/client/req';
import type { ProjectRate } from '@/api/types/project-rate.types';

export default function ProjectRatesEditor({
	projectId
}: {
	projectId: number;
}) {
	const [form] = Form.useForm<{ rates: ProjectRate[] }>();
	const [saving, setSaving] = useState(false);
	const [messageApi, holder] = message.useMessage();
	const rates = useQuery({
		queryKey: ['project-rates', projectId],
		queryFn: () => getProjectRates(projectId)
	});
	const users = useQuery({ queryKey: ['users'], queryFn: getClientUsersReq });
	const submit = async ({ rates: values }: { rates: ProjectRate[] }) => {
		setSaving(true);
		try {
			await saveProjectRates(projectId, values ?? []);
			await rates.refetch();
			messageApi.success('Ставки сохранены');
		} catch (error) {
			messageApi.error(
				error instanceof Error ? error.message : 'Не удалось сохранить ставки'
			);
		} finally {
			setSaving(false);
		}
	};
	if (rates.isLoading || users.isLoading) {
		return <Card loading />;
	}
	if (rates.isError || users.isError) {
		return <Card>Не удалось загрузить ставки или пользователей</Card>;
	}
	return (
		<Card title="Ставки участников проекта">
			{holder}
			<p>
				Если ставка для участника и роли не указана, применяется его ставка по
				умолчанию. Ставка сохраняется при назначении на задачу.
			</p>
			<p>
				Если хотя бы одна задача проекта в работе или завершена, ставки активных
				исполнителей нельзя добавлять, изменять или удалять.
			</p>
			<Form
				form={form}
				layout="vertical"
				initialValues={{ rates: rates.data ?? [] }}
				onFinish={submit}
			>
				<Form.List name="rates">
					{(fields, { add, remove }) => (
						<>
							{fields.map(({ key, name, ...rest }) => (
								<Space key={key} align="baseline" wrap>
									<Form.Item
										{...rest}
										name={[name, 'user_id']}
										label="Участник"
										rules={[{ required: true }]}
									>
										<Select
											className={styles.userSelect}
											options={(users.data?.users ?? [])
												.filter((u) => u.is_active && u.role !== 'CLIENT')
												.map((u) => ({ value: u.id, label: u.name }))}
										/>
									</Form.Item>
									<Form.Item
										{...rest}
										name={[name, 'role']}
										label="Роль"
										rules={[{ required: true, whitespace: true }, { max: 15 }]}
									>
										<Input placeholder="Backend" maxLength={15} />
									</Form.Item>
									<Form.Item
										{...rest}
										name={[name, 'hourly_rate']}
										label="₽/ч"
										rules={[{ required: true, type: 'number', min: 0 }]}
									>
										<InputNumber min={0} precision={0} />
									</Form.Item>
									<Button onClick={() => remove(name)}>Удалить</Button>
								</Space>
							))}
							<Button onClick={() => add()}>Добавить ставку</Button>
						</>
					)}
				</Form.List>
				<div>
					<Button type="primary" htmlType="submit" loading={saving}>
						Сохранить ставки
					</Button>
				</div>
			</Form>
		</Card>
	);
}
