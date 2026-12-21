'use client';

import { PlusOutlined } from '@ant-design/icons';
import {
	Form,
	Input,
	InputNumber,
	message,
	Modal,
	Select,
	Space,
	Typography
} from 'antd';
import { useMemo } from 'react';
import { useQuery } from '@tanstack/react-query';
import { getProjectRates } from '@/api/requests/project/get_rates/client/req';

import { Executor } from '@/entities/executor.interface';
import { User } from '@/entities/user.interface';
import styles from './index.module.css';
import EmailInvitationForm from '../EmailInvitationForm';

interface AddFormValues {
	userId: User['id'];
	role: string;
	customRole?: string;
	hours?: number;
	planned?: number;
}

const ROLE_OPTIONS = [
	{ value: 'Frontend', label: 'Frontend' },
	{ value: 'Backend', label: 'Backend' },
	{ value: 'DevOps', label: 'DevOps' },
	{ value: 'Tech Lead', label: 'Tech Lead' },
	{ value: 'QA', label: 'QA' },
	{ value: 'Designer', label: 'Designer' },
	{ value: 'Analyst', label: 'Analyst' },
	{ value: 'Other', label: 'Другое' }
];

const OTHER_ROLE = 'Other';

const getUserLabel = (user: User) => user.name ?? user.email ?? String(user.id);

function getHourlyRateText(
	isError: boolean,
	isFetching: boolean,
	rate: number | null | undefined
): string {
	if (isError) {
		return 'не удалось загрузить';
	}
	if (isFetching) {
		return 'загрузка…';
	}
	if (rate == null) {
		return 'не задана';
	}
	return `${rate} ₽/ч`;
}

export default function AddAssigneeForm({
	save,
	isOpen,
	onClose,
	users,
	projectId,
	taskId
}: {
	onClose: () => void;
	isOpen: boolean;
	save: (assignee: Executor) => void | Promise<unknown>;
	users?: User[];
	projectId?: number | null;
	taskId?: number;
}) {
	const [form] = Form.useForm<AddFormValues>();
	const role = Form.useWatch('role', form);
	const customRole = Form.useWatch('customRole', form);
	const userId = Form.useWatch('userId', form);
	const rates = useQuery({
		queryKey: ['project-rates', projectId],
		queryFn: () => getProjectRates(projectId!),
		enabled: isOpen && projectId != null
	});
	const qualifications = users?.find((user) => user.id === userId)?.qualifications ?? [];
	const roleOptions = qualifications.length > 0
		? qualifications.map(({ role }) => ({ value: role, label: role }))
		: ROLE_OPTIONS;
	const selectedRole = role === OTHER_ROLE ? customRole?.trim() : role;
	const rate =
		rates.data?.find((r) => r.user_id === userId && r.role === selectedRole)
			?.hourly_rate ?? users?.find((u) => u.id === userId)?.hourlyRate;

	const userOptions = useMemo(
		() =>
			users?.map((u) => ({
				value: u.id,
				label: getUserLabel(u)
			})),
		[users]
	);

	const submitAdd = async () => {
		try {
			const values = await form.validateFields();

			const user = users?.find((u) => u.id === values.userId);
			if (!user) {
				message.error('Пользователь не найден');
				return;
			}

			const userLabel = getUserLabel(user);

			const finalRole =
				values.role === OTHER_ROLE ? values.customRole!.trim() : values.role;

			const newExecutor: Executor = {
				userId: values.userId,
				login: user.login,
				email: user.email,
				userName: userLabel,
				roleInTask: finalRole,
				hours: values.hours ?? 0,
				planned: values.planned ?? 1,
				hourlyRate: rate,
				isActive: true
			};
			await save(newExecutor);

			message.success(`${userLabel} добавлен`);
			onClose();
		} catch {
			/* ошибки валидации покажет сама Form */
		}
	};

	return (
		<Modal
			open={isOpen}
			title="Добавить исполнителя"
			onCancel={onClose}
			onOk={submitAdd}
			okText="Добавить"
			cancelText="Отмена"
			destroyOnHidden
			okButtonProps={{ icon: <PlusOutlined /> }}
		>
			{taskId != null && (
				<EmailInvitationForm taskId={taskId} onSuccess={onClose} />
			)}
			<Form
				form={form}
				className={styles.form}
				layout="vertical"
				requiredMark={false}
				initialValues={{
					role: 'Backend',
					hours: 0,
					planned: 1
				}}
			>
				<Form.Item
					name="userId"
					label="Пользователь"
					rules={[{ required: true, message: 'Выберите пользователя' }]}
				>
					<Select
						showSearch={{
							optionFilterProp: 'label',
							filterOption: (input, option) =>
								String(option?.label ?? '')
									.toLowerCase()
									.includes(input.toLowerCase())
						}}
						placeholder="Выберите из списка"
						options={userOptions}
						onChange={(id) => form.setFieldsValue({ role: users?.find((user) => user.id === id)?.qualifications?.[0]?.role ?? 'Backend', customRole: undefined })}
						autoFocus
					/>
				</Form.Item>

				<Form.Item
					name="role"
					label="Роль"
					rules={[{ required: true, message: 'Выберите роль' }]}
				>
					<Select placeholder="Роль" options={roleOptions} />
				</Form.Item>

				{role === OTHER_ROLE && (
					<Form.Item
						name="customRole"
						label="Своя роль"
						rules={[
							{ required: true, message: 'Укажите роль' },
							{ max: 15, message: 'Максимум 15 символов' },
							{
								validator: (_, value) =>
									value && !value.trim()
										? Promise.reject(new Error('Роль не может быть пустой'))
										: Promise.resolve()
							}
						]}
					>
						<Input placeholder="Например, SRE" autoFocus />
					</Form.Item>
				)}

				<Typography.Paragraph>
					Почасовая ставка:{' '}
					{getHourlyRateText(rates.isError, rates.isFetching, rate)}
				</Typography.Paragraph>

				<Space size={12} className={styles.hoursRow}>
					<Form.Item
						name="hours"
						label="Факт, ч"
						rules={[
							{ type: 'number', min: 0, message: 'Не может быть меньше 0' }
						]}
					>
						<InputNumber min={0} step={0.5} placeholder="0" />
					</Form.Item>

					<Form.Item
						name="planned"
						label="План, ч"
						rules={[{ type: 'number', min: 0.5, message: 'Минимум 0.5 ч' }]}
					>
						<InputNumber min={0.5} step={0.5} placeholder="1" />
					</Form.Item>
				</Space>
			</Form>
		</Modal>
	);
}
