'use client';

import { Button, Form, Input, InputNumber, message, Modal } from 'antd';
import { useState } from 'react';
import { useQueryClient } from '@tanstack/react-query';
import inviteToTask from '@/api/requests/invitation/task/client/req';

/** Invite a new executor or assign an existing member to a saved task by email. */
export default function EmailInvitationForm({
	taskId,
	onSuccess
}: {
	taskId: number;
	onSuccess: () => void;
}) {
	const [open, setOpen] = useState(false);
	const [pending, setPending] = useState(false);
	const queryClient = useQueryClient();
	const [form] = Form.useForm<{
		email: string;
		role: string;
		planned: number;
	}>();
	const submit = async () => {
		const values = await form.validateFields().catch(() => null);
		if (!values) {
			return;
		}
		setPending(true);
		try {
			const result = await inviteToTask({
				task_id: taskId,
				email: values.email.trim(),
				role_in_task: values.role.trim(),
				planned: values.planned
			});
			await Promise.all([
				queryClient.invalidateQueries({ queryKey: ['tasks'] }),
				queryClient.invalidateQueries({ queryKey: ['task-activity'] })
			]);
			message.success(
				result.status === 'assigned'
					? 'Исполнитель назначен'
					: 'Приглашение отправлено на email'
			);
			setOpen(false);
			form.resetFields();
			onSuccess();
		} catch (error) {
			message.error(
				error instanceof Error ? error.message : 'Не удалось пригласить'
			);
		} finally {
			setPending(false);
		}
	};
	return (
		<>
			<Button onClick={() => setOpen(true)}>Пригласить по email</Button>
			<Modal
				title="Пригласить исполнителя по email"
				open={open}
				onCancel={() => {
					if (!pending) {
						setOpen(false);
					}
				}}
				onOk={submit}
				confirmLoading={pending}
				okText="Пригласить"
				cancelText="Отмена"
				cancelButtonProps={{ disabled: pending }}
			>
				<p>
					Участник вашей организации будет назначен сразу. Новый пользователь
					получит письмо со ссылкой для регистрации на 7 дней.
				</p>
				<Form
					form={form}
					layout="vertical"
					initialValues={{ role: 'Backend', planned: 1 }}
				>
					<Form.Item
						name="email"
						label="Email"
						rules={[
							{ required: true },
							{ type: 'email', message: 'Введите корректный email' }
						]}
					>
						<Input type="email" maxLength={255} />
					</Form.Item>
					<Form.Item
						name="role"
						label="Роль в задаче"
						rules={[{ required: true, whitespace: true }, { max: 15 }]}
					>
						<Input maxLength={15} />
					</Form.Item>
					<Form.Item
						name="planned"
						label="План, ч"
						rules={[
							{ required: true },
							{ type: 'number', min: 0, max: 9999.99 }
						]}
					>
						<InputNumber min={0} max={9999.99} precision={2} />
					</Form.Item>
				</Form>
			</Modal>
		</>
	);
}
