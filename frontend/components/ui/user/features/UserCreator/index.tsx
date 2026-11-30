'use client';
import styles from './index.module.css';
import WorkScheduleFields from '@/components/ui/shared/WorkScheduleFields';
import { defaultWorkSchedule } from '@/entities/work-schedule.interface';
import RoleQualifications from '@/components/ui/user/features/RoleQualifications';
import type { CreateUserRequest } from '@/api/requests/user/create_user/types';
import { TenantRole } from '@/entities/user.interface';
import {
	Button,
	Card,
	Form,
	Input,
	InputNumber,
	message,
	Select,
	Space,
	Switch,
	Typography
} from 'antd';
import { useRouter } from 'next/navigation';
import { useState } from 'react';
import createUserReq from '@/api/requests/user/create_user/client/req';
import useQualificationEnabled from '@/hooks/useQualificationEnabled';

export default function UserCreator({ tenantId }: { tenantId: number }) {
	const [form] = Form.useForm<CreateUserRequest>();
	const qualificationEnabled = useQualificationEnabled();
	const [saving, setSaving] = useState(false);
	const router = useRouter();

	const onCreate = async (user: CreateUserRequest) => {
		setSaving(true);
		const normalized =
			user.role === TenantRole.CLIENT
				? { ...user, hourly_rate: undefined }
				: user;

		try {
			await createUserReq({
				...normalized,
				qualifications:
					qualificationEnabled && user.role !== TenantRole.CLIENT
						? normalized.qualifications
						: undefined,
				tenant_id: tenantId
			});
			router.push('/users');
			router.refresh();
			message.success('Пользователь создан');
		} catch (e) {
			console.error('Ошибка создания', e);
			message.error('Ошибка создания пользователя');
		} finally {
			setSaving(false);
		}
	};

	return (
		<section className={styles.page}>
			<Typography.Title level={2}>Создание пользователя</Typography.Title>
			<Card className={styles.formCard}>
				<Form
					form={form}
					onValuesChange={(changed) => {
						if (changed.role === TenantRole.CLIENT) {
							form.setFieldValue('qualifications', []);
						}
					}}
					onFinish={onCreate}
					disabled={saving}
					layout="vertical"
					initialValues={{
						role: TenantRole.TEAM,
						work_schedule: defaultWorkSchedule,
						is_active: true,
						qualifications: []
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

					<Form.Item noStyle shouldUpdate>
						{({ getFieldValue }) =>
							qualificationEnabled &&
							getFieldValue('role') !== TenantRole.CLIENT ? (
									<RoleQualifications />
								) : null
						}
					</Form.Item>
					<Form.Item label="Активен" name="is_active" valuePropName="checked">
						<Switch />
					</Form.Item>
					<Form.Item noStyle shouldUpdate>
						{({ getFieldValue }) =>
							getFieldValue('role') !== TenantRole.CLIENT ? (
								<WorkScheduleFields />
							) : null
						}
					</Form.Item>
					<Space wrap>
						<Button type="primary" htmlType="submit" loading={saving}>
							Создать
						</Button>
						<Button onClick={() => router.push('/users')}>Отмена</Button>
					</Space>
				</Form>
			</Card>
		</section>
	);
}
