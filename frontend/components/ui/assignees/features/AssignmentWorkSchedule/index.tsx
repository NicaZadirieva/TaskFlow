'use client';

import { useEffect, useState } from 'react';
import { Button, Form, Modal, Switch, Typography, message } from 'antd';
import { useQueryClient } from '@tanstack/react-query';
import type { Executor } from '@/entities/executor.interface';
import {
	defaultWorkSchedule,
	type WorkSchedule
} from '@/entities/work-schedule.interface';
import WorkScheduleFields from '@/components/ui/shared/WorkScheduleFields';
import changeWorkSchedule from '@/api/requests/executor/change_work_schedule/client/req';

/** Lets owners override a specialist's schedule for the task's project. */
export default function AssignmentWorkSchedule({
	assignee,
	taskId
}: {
	assignee: Executor;
	taskId: number;
}) {
	const [open, setOpen] = useState(false);
	const [saving, setSaving] = useState(false);
	const [form] = Form.useForm<{
		use_default: boolean;
		work_schedule: WorkSchedule;
	}>();
	const queryClient = useQueryClient();
	const useDefault = Form.useWatch('use_default', form);
	useEffect(() => {
		if (open) {
			form.setFieldsValue({
				use_default: !assignee.work_schedule,
				work_schedule:
					assignee.effective_work_schedule ??
					assignee.work_schedule ??
					defaultWorkSchedule
			});
		}
	}, [open, form, assignee.effective_work_schedule, assignee.work_schedule]);
	const save = async () => {
		try {
			const values = await form.validateFields();
			setSaving(true);
			await changeWorkSchedule({
				task_id: taskId,
				user_id: assignee.userId,
				assignment_id: assignee.id,
				work_schedule: values.use_default ? null : {
					...defaultWorkSchedule,
					...(assignee.effective_work_schedule ?? assignee.work_schedule),
					...values.work_schedule
				}
			});
			await queryClient.invalidateQueries({ queryKey: ['tasks'] });
			await queryClient.invalidateQueries({ queryKey: ['task', taskId] });
			setOpen(false);
			message.success('Рабочие часы сохранены');
		} catch {
			message.error('Не удалось сохранить рабочие часы. Проверьте настройки.');
		} finally {
			setSaving(false);
		}
	};
	return (
		<>
			<Button
				size="small"
				onClick={() => {
					setOpen(true);
				}}
			>
				Рабочие часы
			</Button>
			<Modal
				open={open}
				title={`Рабочие часы — ${assignee.userName}`}
				onOk={save}
				onCancel={() => {
					if (!saving) {
						setOpen(false);
					}
				}}
				confirmLoading={saving}
				okText="Сохранить"
				cancelText="Отмена"
			>
				<Form form={form} layout="vertical" disabled={saving}>
					<Form.Item
						name="use_default"
				label="Использовать настройки профиля для проекта"
						valuePropName="checked"
					>
						<Switch />
					</Form.Item>
					{useDefault ? (
						<Typography.Paragraph>
							Применяются рабочие часы специалиста из профиля во всех задачах проекта.
						</Typography.Paragraph>
					) : (
						<WorkScheduleFields />
					)}
				</Form>
			</Modal>
		</>
	);
}
