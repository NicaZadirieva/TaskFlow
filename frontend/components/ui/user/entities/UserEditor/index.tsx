'use client';

import styles from './index.module.css';
import WorkScheduleFields from '@/components/ui/shared/WorkScheduleFields';
import { defaultWorkSchedule } from '@/entities/work-schedule.interface';
import RoleQualifications from '@/components/ui/user/features/RoleQualifications';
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
				work_schedule: editingRecord.work_schedule ?? defaultWorkSchedule,
				email: editingRecord.email,
				role: editingRecord.role,
				isActive: editingRecord.isActive,
				hourlyRate: editingRecord.hourlyRate,
				qualifications: editingRecord.qualifications ?? []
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
			let qualifications: User['qualifications'];
			if (user.role === TenantRole.CLIENT) {
				qualifications = [];
			} else if (qualificationEnabled) {
				qualifications = user.qualifications ?? [];
			}
			const updated = {
				...editingRecord,
				...user,
				qualifications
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
				onValuesChange={(changed) => {
					if (changed.role === TenantRole.CLIENT) {
						form.setFieldValue('qualifications', []);
					}
				}}
				layout="vertical"
				preserve={false}
				// key заставляет форму пересоздаваться при смене редактируемой записи,
				// чтобы initialValues гарантированно применились
				key={String(editingRecord?.id ?? 'new')}
				initialValues={
					editingRecord
						? {
							name: editingRecord.name,
							work_schedule:
									editingRecord.work_schedule ?? defaultWorkSchedule,
							email: editingRecord.email,
							role: editingRecord.role,
							isActive: editingRecord.isActive,
							hourlyRate: editingRecord.hourlyRate,
							qualifications: editingRecord.qualifications ?? []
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
						qualificationEnabled &&
						getFieldValue('role') !== TenantRole.CLIENT ? (
								<RoleQualifications />
							) : null
					}
				</Form.Item>
				<Form.Item label="Активен" name="isActive" valuePropName="checked">
					<Switch />
				</Form.Item>
				<Form.Item noStyle shouldUpdate>
					{({ getFieldValue }) =>
						getFieldValue('role') !== TenantRole.CLIENT ? (
							<WorkScheduleFields />
						) : null
					}
				</Form.Item>
			</Form>
		</Modal>
	);
}
