'use client';
import styles from './index.module.css';
import type { CreateUserRequest } from '@/api/requests/user/create_user/types';
import { TenantRole } from '@/entities/user.interface';
import { Form, Input, InputNumber, message, Modal, Select, Switch } from 'antd';
import { useRouter } from 'next/navigation';
import createUserReq from '@/api/requests/user/create_user/client/req';

export default function UserCreator({ tenantId }: { tenantId: number }) {
	const [form] = Form.useForm<CreateUserRequest>();
	const router = useRouter();

	const onCreate = async (user: CreateUserRequest) => {
		const normalized =
			user.role === TenantRole.CLIENT
				? { ...user, hourly_rate: undefined }
				: user;

		try {
			await createUserReq({ ...normalized, tenant_id: tenantId });
			router.push('/users');
			message.success('Пользователь создан');
		} catch (e) {
			console.error('Ошибка создания', e);
			message.error('Ошибка создания пользователя');
		}
	};

	const handleSave = async () => {
		try {
			const user = await form.validateFields();
			await onCreate(user);
		} catch {
			// Валидация не прошла — ничего не делаем
		}
	};

	return (
		<Modal
			title="Создание пользователя"
			open
			onOk={handleSave}
			okText="Создать"
			cancelText="Отмена"
			onCancel={() => router.back()}
			destroyOnHidden
		>
			<Form
				form={form}
				layout="vertical"
				initialValues={{
					role: TenantRole.TEAM,
					is_active: true
				}}
			>
				<Form.Item
					label="Логин"
					name="login"
					rules={[{ required: true, message: 'Введите логин' }]}
				>
					<Input autoComplete="off" />
				</Form.Item>
				<Form.Item
					label="Пароль"
					name="password"
					rules={[{ required: true, message: 'Введите пароль' }]}
				>
					<Input.Password autoComplete="new-password" />
				</Form.Item>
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

				<Form.Item
					noStyle
					shouldUpdate={(previous, current) => previous.role !== current.role}
				>
					{({ getFieldValue }) =>
						getFieldValue('role') !== TenantRole.CLIENT ? (
							<Form.Item
								label="Стоимость в час ₽/ч"
								name="hourly_rate"
								preserve={false}
							>
								<InputNumber min={0} className={styles.hourlyRateInput} />
							</Form.Item>
						) : null
					}
				</Form.Item>

				<Form.Item label="Активен" name="is_active" valuePropName="checked">
					<Switch />
				</Form.Item>
			</Form>
		</Modal>
	);
}
