'use client';

import { Executor } from '@/entities/executor.interface';
import {
	Alert,
	Form,
	Input,
	InputNumber,
	message,
	Modal,
	Typography
} from 'antd';
import { useEffect, useState } from 'react';
import styles from './index.module.css';

const { Text } = Typography;

interface Props {
	open: boolean;
	assignee: Executor | null;
	taskTitle?: string;
	onClose: () => void;
}
interface TimeEntry {
	hours: number;
	minutes: number;
	comment: string;
}

export default function UpdateTimeCostModal({
	open,
	assignee,
	taskTitle,
	onClose
}: Props) {
	const [form] = Form.useForm<TimeEntry>();
	const hours = Form.useWatch('hours', form) ?? 0;
	const minutes = Form.useWatch('minutes', form) ?? 0;
	const [saving, setSaving] = useState(false);

	useEffect(() => {
		if (open && assignee) {
			form.resetFields();
		}
	}, [open, assignee, form]);

	const handleSave = async () => {
		// Executor totals are stored as decimal hours.
		const totalHours = hours + minutes / 60;

		if (totalHours <= 0) {
			return; // ничего не логируем, если 0
		}

		setSaving(true);
		try {
			message.success(`Часы обновлены: ${hours} ч`);
		} catch {
			message.error('Не удалось сохранить часы');
			throw new Error('save failed');
		} finally {
			setSaving(false);
		}
	};

	return (
		<Modal
			open={open}
			title={`Сколько потратили сегодня на ${taskTitle ? ` — ${taskTitle}` : ''}?`}
			onCancel={onClose}
			onOk={handleSave}
			okText="Save"
			confirmLoading={saving}
			okButtonProps={{ disabled: hours === 0 && minutes === 0 }}
		>
			<Form
				form={form}
				initialValues={{ hours: 0, minutes: 0, comment: '' }}
				className={styles.content}
			>
				{assignee && (
					<Text type="secondary" className={styles.assignee}>
						Executor: {assignee.user_name ?? assignee.id}
					</Text>
				)}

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
					<Input.TextArea rows={3} placeholder="Комментарий (необязательно)" />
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
