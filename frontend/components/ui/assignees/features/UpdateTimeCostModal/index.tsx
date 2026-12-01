'use client';

import { Executor } from '@/entities/executor.interface';
import addHours from '@/api/requests/executor/add_hours/client/req';
import { useQueryClient } from '@tanstack/react-query';
import {
	Alert,
	Form,
	Input,
	InputNumber,
	message,
	Modal,
    Select,
	Typography
} from 'antd';
import { useEffect, useState } from 'react';
import styles from './index.module.css';

const { Text } = Typography;

interface Props {
	open: boolean;
	taskId: number;
	assignee: Executor | null;
    assignees?: Executor[];
	taskTitle?: string;
	onClose: () => void;
}
interface TimeEntry {
	local_started_at: string;
	hours: number;
	minutes: number;
	comment: string;
}

export default function UpdateTimeCostModal({
	open,
	taskId,
	assignee: initialAssignee,
    assignees,
	taskTitle,
	onClose
}: Props) {
    const [selectedId, setSelectedId] = useState<number>();
    const assignee = assignees?.find((entry) => entry.id === selectedId) ?? initialAssignee;
    const [form] = Form.useForm<TimeEntry>();
	const queryClient = useQueryClient();
	const hours = Form.useWatch('hours', form) ?? 0;
	const minutes = Form.useWatch('minutes', form) ?? 0;
	const [saving, setSaving] = useState(false);

	useEffect(() => {
		if (open && assignee) {
			form.resetFields();
		}
	}, [open, assignee, form]);

	const handleSave = async () => {
		try {
			await form.validateFields();
		} catch {
			return;
		}
		const totalHours = hours + minutes / 60;

		if (
			saving ||
			!assignee?.id ||
			assignee.removed ||
			!Number.isFinite(totalHours) ||
			totalHours <= 0 ||
			hours < 0 ||
			hours > 23 ||
			minutes < 0 ||
			minutes > 59
		) {
			return;
		}

		setSaving(true);
		try {
			await addHours({
				id: assignee.id,
				task_id: taskId,
				user_id: assignee.userId,
				today_hours_to_add: totalHours,
				local_started_at: form.getFieldValue('local_started_at'),
				comment: form.getFieldValue('comment')?.trim() || undefined
			});
			void queryClient.invalidateQueries({ queryKey: ['tasks'] });
			void queryClient.invalidateQueries({ queryKey: ['deadline-warnings'] });
			void queryClient.invalidateQueries({ queryKey: ['overtime-warnings'] });
			void queryClient.invalidateQueries({ queryKey: ['task', taskId] });
			message.success(`Добавлено: ${hours} ч ${minutes} мин`);
			onClose();
		} catch {
			message.error('Не удалось сохранить часы');
		} finally {
			setSaving(false);
		}
	};

	return (
		<Modal
			open={open}
			title={`Учёт рабочего времени${taskTitle ? ` — ${taskTitle}` : ''}`}
			onCancel={() => {
				if (!saving) {
					onClose();
				}
			}}
			onOk={handleSave}
			okText="Сохранить"
			cancelText="Отмена"
			cancelButtonProps={{ disabled: saving }}
			confirmLoading={saving}
			okButtonProps={{
				disabled:
					!assignee?.id || assignee.removed || (hours === 0 && minutes === 0)
			}}
		>
			<Form
				form={form}
				initialValues={{ hours: 0, minutes: 0, comment: '' }}
				disabled={saving}
				className={styles.content}
			>
				{assignee && (
					<Text type="secondary" className={styles.assignee}>
						Исполнитель: {assignee.userName ?? assignee.id}
					</Text>
				)}

                {assignees && assignees.length > 1 && (
                    <Form.Item label="Роль в задаче">
                        <Select aria-label="Роль для учёта часов" value={assignee?.id}
                            onChange={setSelectedId}
                            options={assignees.map((entry) => ({ value: entry.id, label: entry.roleInTask }))} />
                    </Form.Item>
                )}
                <Form.Item
                    name="local_started_at"
					label="Дата и время начала у специалиста"
					rules={[{ required: true, message: 'Укажите местное время начала' }]}
				>
					<Input type="datetime-local" />
				</Form.Item>
				<Text type="secondary">
					Без пересчёта часового пояса. Длительность учитывается с указанного
					начала, в том числе после полуночи.
				</Text>
				<div className={styles.timeRow}>
					<div className={styles.timeField}>
						<Text className={styles.timeLabel}>Часы</Text>
						<Form.Item name="hours" noStyle>
							<InputNumber
								min={0}
								max={23}
								precision={0}
								className={styles.timeInput}
							/>
						</Form.Item>
					</div>
					<div className={styles.timeField}>
						<Text className={styles.timeLabel}>Минуты</Text>
						<Form.Item name="minutes" noStyle>
							<InputNumber
								min={0}
								max={59}
								precision={0}
								className={styles.timeInput}
							/>
						</Form.Item>
					</div>
				</div>

				<Form.Item name="comment" noStyle>
					<Input.TextArea
						rows={3}
						maxLength={5000}
						aria-label="Комментарий"
						placeholder="Комментарий (необязательно)"
					/>
				</Form.Item>

				<Alert
					type="info"
					showIcon
					title={`Итого: ${hours} ч ${minutes} мин`}
					className={styles.total}
				/>
			</Form>
		</Modal>
	);
}
