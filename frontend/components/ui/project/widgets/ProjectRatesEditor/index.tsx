'use client';

import styles from './index.module.css';
import {
	Button,
	Alert,
	Card,
	Collapse,
	Empty,
	Form,
	Input,
	InputNumber,
	Select,
	Typography,
	message
} from 'antd';
import { useQuery, useQueryClient } from '@tanstack/react-query';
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
	const [dirty, setDirty] = useState(false);
	const queryClient = useQueryClient();
	const currentRates = Form.useWatch('rates', form) ?? [];
	const [messageApi, holder] = message.useMessage();
	const rates = useQuery({
		queryKey: ['project-rates', projectId],
		queryFn: () => getProjectRates(projectId)
	});
	const users = useQuery({
		queryKey: ['users'],
		queryFn: () => getClientUsersReq().then((d) => d.users)
	});
	const submit = async ({ rates: values }: { rates: ProjectRate[] }) => {
		setSaving(true);
		try {
			const normalized = (values ?? []).map((rate) => ({
				...rate,
				role: rate.role.trim()
			}));
			await saveProjectRates(projectId, normalized);
			queryClient.setQueryData(['project-rates', projectId], normalized);
			form.setFieldsValue({ rates: normalized });
			setDirty(false);
			messageApi.success('Роли и ставки сохранены');
		} catch (error) {
			messageApi.error(
				error instanceof Error ? error.message : 'Не удалось сохранить ставки'
			);
		} finally {
			setSaving(false);
		}
	};
	const getRateHint = (userId?: number, role?: string) => {
		if (userId == null) {
			return 'Сначала выберите специалиста, затем укажите его роль и ставку.';
		}
		if (!role?.trim()) {
			return 'Укажите роль специалиста в задачах проекта — ставка сохраняется отдельно для каждой роли.';
		}
		const saved = rates.data?.find(
			(rate) => rate.user_id === userId && rate.role === role?.trim()
		);
		if (saved) {
			return `Сохранённая ставка для этой роли: ${saved.hourly_rate.toLocaleString('ru-RU')} ₽/ч.`;
		}
		const user = users.data?.find((user) => user.id === userId);
		if (user?.hourly_rate != null) {
			return `Для этой роли в проекте ставка ещё не задана. По умолчанию применяется ${user.hourly_rate.toLocaleString('ru-RU')} ₽/ч. Укажите и сохраните согласованную ставку вместе с ролью.`;
		}
		return 'Для этой роли нет ставки в проекте, и у специалиста нет ставки по умолчанию. Укажите ₽/ч и сохраните роль со ставкой до назначения на задачу.';
	};
	if (rates.isLoading || users.isLoading) {
		return <Card loading />;
	}
	if (rates.isError || users.isError) {
		return (
			<Card>
				<Alert
					type="error"
					title="Не удалось загрузить ставки или пользователей"
					action={
						<Button
							onClick={() => {
								void rates.refetch();
								void users.refetch();
							}}
						>
							Повторить
						</Button>
					}
				/>
			</Card>
		);
	}
	return (
		<Card title="Роли и ставки специалистов">
			{holder}
			<Typography.Paragraph type="secondary">
				Одна строка — специалист, его роль в задаче и ставка за час в этом
				проекте. Для другой роли добавьте отдельную строку.
			</Typography.Paragraph>
			<Collapse
				className={styles.guide}
				items={[
					{
						key: 'help',
						label: 'Как настроить почасовую оплату: пошаговая подсказка',
						children: (
							<ol className={styles.steps}>
								<li>
									Согласуйте бюджет в рублях и плановое количество часов. Эти
									значения не задают ставку специалиста.
								</li>
								<li>
									Выберите специалиста, укажите роль и ставку. Если подходит
									ставка по умолчанию, перенесите её кнопкой под строкой.
								</li>
								<li>
									Нажмите «Сохранить роли и ставки», затем назначьте специалиста
									на задачу с точно такой же ролью. При назначении ставка
									фиксируется в задаче.
								</li>
								<li>
									Если ставка проекта не задана для этой пары специалиста и
									роли, используется ставка специалиста по умолчанию. Если нет и
									её, стоимость часов не будет учтена в бюджете.
								</li>
								<li>
									Изменения ставок не пересчитывают уже существующие назначения.
									Если хотя бы одна задача в работе или завершена, ставки
									активных исполнителей проекта нельзя добавлять, менять или
									удалять.
								</li>
							</ol>
						)
					}
				]}
			/>
			<Form
				form={form}
				layout="vertical"
				initialValues={{ rates: rates.data ?? [] }}
				onFinish={submit}
				disabled={saving}
				onValuesChange={() => setDirty(true)}
			>
				<Form.List name="rates">
					{(fields, { add, remove }) => (
						<>
							{fields.length === 0 && (
								<Empty
									description="В проекте пока нет согласованных ставок. Добавьте специалиста и сохраните его роль со ставкой."
									image={Empty.PRESENTED_IMAGE_SIMPLE}
								/>
							)}
							{fields.map(({ key, name, ...rest }) => (
								<div key={key} className={styles.rateCard}>
									<div className={styles.row}>
										<Form.Item
											{...rest}
											name={[name, 'user_id']}
											label="Специалист"
											rules={[
												{ required: true, message: 'Выберите специалиста' }
											]}
										>
											<Select
												className={styles.userSelect}
												placeholder="Выберите специалиста"
												onChange={() =>
													form.setFieldValue(
														['rates', name, 'hourly_rate'],
														undefined
													)
												}
												showSearch={{ optionFilterProp: 'label' }}
												options={(users.data ?? [])
													.filter((u) => u.is_active && u.role !== 'CLIENT')
													.map((u) => ({ value: u.id, label: u.name }))}
											/>
										</Form.Item>
										<Form.Item
											{...rest}
											name={[name, 'role']}
											label="Роль"
											rules={[
												{
													required: true,
													whitespace: true,
													message: 'Укажите роль в задаче'
												},
												{ max: 15, message: 'Не более 15 символов' },
												{
													validator: async (_, value) => {
														const rows: ProjectRate[] =
															form.getFieldValue('rates') ?? [];
														if (
															rows.some(
																(row, index) =>
																	index !== name &&
																	row?.user_id === rows[name]?.user_id &&
																	row?.role?.trim() === value?.trim()
															)
														) {
															throw new Error(
																'У специалиста уже есть ставка для этой роли'
															);
														}
													}
												}
											]}
										>
											<Input placeholder="Backend" maxLength={15} />
										</Form.Item>
										<Form.Item
											{...rest}
											name={[name, 'hourly_rate']}
											label="Ставка, ₽/ч"
											rules={[
												{
													required: true,
													type: 'number',
													min: 0,
													message: 'Укажите ставку от 0 ₽/ч'
												}
											]}
										>
											<InputNumber
												className={styles.userSelect}
												min={0}
												precision={0}
												placeholder="Например, 1500"
											/>
										</Form.Item>
										<Button
											danger
											onClick={() => {
												remove(name);
												setDirty(true);
											}}
											aria-label={`Удалить строку ставки ${name + 1}`}
										>
											Удалить
										</Button>
									</div>
									<Alert
										type="info"
										showIcon
										title={getRateHint(
											currentRates[name]?.user_id,
											currentRates[name]?.role
										)}
									/>
									{users.data?.find(
										(user) => user.id === currentRates[name]?.user_id
									)?.hourly_rate != null && (
										<Button
											type="link"
											onClick={() => {
												const user = users.data?.find(
													(user) => user.id === currentRates[name]?.user_id
												);
												form.setFieldValue(
													['rates', name, 'hourly_rate'],
													user?.hourly_rate
												);
												setDirty(true);
											}}
										>
											Подставить ставку по умолчанию
										</Button>
									)}
								</div>
							))}
							<Button
								type="dashed"
								block
								onClick={() => {
									add();
									setDirty(true);
								}}
							>
								Добавить специалиста и роль
							</Button>
						</>
					)}
				</Form.List>
				<div className={styles.actions}>
					<Button
						type="primary"
						htmlType="submit"
						loading={saving}
						disabled={!dirty}
					>
						Сохранить роли и ставки
					</Button>
					<Button
						disabled={!dirty || saving}
						onClick={() => {
							form.setFieldsValue({ rates: rates.data ?? [] });
							setDirty(false);
						}}
					>
						Отменить изменения
					</Button>
					{dirty && (
						<Typography.Text type="warning" role="status">
							Есть несохранённые изменения
						</Typography.Text>
					)}
				</div>
			</Form>
		</Card>
	);
}
