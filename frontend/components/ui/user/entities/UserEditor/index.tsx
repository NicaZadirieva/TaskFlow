'use client';

import styles from './index.module.css';
import { TenantRole, User } from '@/entities/user.interface';
import { Form, Input, InputNumber, Modal, Select, Switch } from 'antd';
import { useEffect } from 'react';

export default function UserEditor({
	onSave,
	onReset,
	editingRecord = null,
	qualificationEnabled = false
}: {
	onSave: (user: User) => Promise<boolean>;
	editingRecord: User | null;
	onReset: () => void;
	qualificationEnabled?: boolean;
}) {
	const [form] = Form.useForm<User>();

	useEffect(() => {
		if (editingRecord) {
			form.setFieldsValue({
				name: editingRecord.name,
				email: editingRecord.email,
				role: editingRecord.role,
				isActive: editingRecord.isActive,
				hourlyRate: editingRecord.hourlyRate,
				qualificationLevel: editingRecord.qualificationLevel ?? null
			});
		}
	}, [editingRecord, form]);

	const closeEdit = () => {
		onReset();
		form.resetFields();
	};

	const handleSave = async () => {
		try {
			const user = await form.validateFields();
			if (!editingRecord) {
				return;
			}
			let qualificationLevel: number | null | undefined;
			if (user.role === TenantRole.CLIENT) {
				qualificationLevel = null;
			} else if (qualificationEnabled) {
				qualificationLevel = user.qualificationLevel ?? null;
			}
			const updated = {
				...editingRecord,
				...user,
				qualificationLevel
			};
			if (await onSave(updated)) {
				closeEdit();
			}
		} catch {
			// Валидация не прошла — ничего не делаем
		}
	};

	return (
		<Modal
			title="Редактирование пользователя"
			open={!!editingRecord}
			onOk={handleSave}
			onCancel={closeEdit}
			okText="Сохранить"
			cancelText="Отмена"
			destroyOnHidden
		>
			<Form
				form={form}
				layout="vertical"
				preserve={false}
				// key заставляет форму пересоздаваться при смене редактируемой записи,
				// чтобы initialValues гарантированно применились
				key={String(editingRecord?.id ?? 'new')}
				initialValues={
					editingRecord
						? {
							name: editingRecord.name,
							email: editingRecord.email,
							role: editingRecord.role,
							isActive: editingRecord.isActive,
							hourlyRate: editingRecord.hourlyRate,
							qualificationLevel: editingRecord.qualificationLevel ?? null
						}
						: undefined
				}
			>
				<Form.Item
					label="Имя"
					name="name"
					rules={[{ required: true, message: 'Введите имя' }]}
				>
					<Input />
				</Form.Item>

				<Form.Item
					label="Email"
					name="email"
					rules={[
						{ required: true, message: 'Введите email' },
						{ type: 'email', message: 'Некорректный email' }
					]}
				>
					<Input />
				</Form.Item>

				<Form.Item
					label="Роль"
					name="role"
					rules={[{ required: true, message: 'Выберите роль' }]}
				>
					<Select
						options={[
							{ value: TenantRole.CLIENT, label: TenantRole.CLIENT },
							{ value: TenantRole.OWNER, label: TenantRole.OWNER },
							{ value: TenantRole.TEAM, label: TenantRole.TEAM }
						]}
					/>
				</Form.Item>

				<Form.Item noStyle shouldUpdate>
					{({ getFieldValue }) =>
						getFieldValue('role') !== TenantRole.CLIENT ? (
							<Form.Item label="Стоимость в час ₽/ч" name="hourlyRate">
								<InputNumber min={0} className={styles.hourlyRateInput} />
							</Form.Item>
						) : null
					}
				</Form.Item>

				<Form.Item noStyle shouldUpdate>
					{({ getFieldValue }) =>
						qualificationEnabled && getFieldValue('role') !== TenantRole.CLIENT ? (
							<Form.Item
								label="Уровень квалификации"
								name="qualificationLevel"
								preserve={false}
								extra="От 1 до 5. Очистите поле, если уровень неизвестен."
							>
								<Select
									allowClear
									placeholder="Не указан"
									options={[1, 2, 3, 4, 5].map((value) => ({
										value, label: `Уровень ${value}`
									}))}
								/>
							</Form.Item>
						) : null
					}
				</Form.Item>
				<Form.Item label="Активен" name="isActive" valuePropName="checked">
					<Switch />
				</Form.Item>
			</Form>
		</Modal>
	);
}
