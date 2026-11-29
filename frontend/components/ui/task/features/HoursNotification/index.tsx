'use client';

import { useMutation, useQueryClient } from '@tanstack/react-query';
import { Alert, Button, Form, Input, InputNumber, Modal, Space, Tag } from 'antd';
import Link from 'next/link';
import { useState } from 'react';
import decideHoursReq from '@/api/requests/executor/planned_hours/decision/client/req';
import disputeHoursReq from '@/api/requests/executor/planned_hours/dispute/client/req';
import type { HoursNotification as Notification, ProposeHours } from '@/api/requests/executor/planned_hours/types';
import styles from './index.module.css';

const statuses = { assigned: 'Назначены плановые часы', pending: 'Часы оспорены — ожидается решение OWNER', accepted: 'Часы приняты', meeting: 'Нужна совместная встреча' };
const amount = (value: string | null) => Number(value ?? 0).toLocaleString('ru-RU', { minimumFractionDigits: 2, maximumFractionDigits: 2 });

/** Shows work details and the estimate review actions allowed by the server. */
export default function HoursNotification({ item }: { item: Notification }) {
	const [open, setOpen] = useState(false);
	const [disputing, setDisputing] = useState(false);
	const queryClient = useQueryClient();
	const [form] = Form.useForm<Pick<ProposeHours, 'hours' | 'reason'>>();
	const refresh = async () => {
		await queryClient.invalidateQueries();
		setDisputing(false);
	};
	const dispute = useMutation({
		mutationFn: (values: Pick<ProposeHours, 'hours' | 'reason'>) => disputeHoursReq(item.assignment_id, { ...values, task_id: item.task_id, version: item.version }),
		onSuccess: refresh
	});
	const decision = useMutation({
		mutationFn: (value: 'accepted' | 'meeting') => decideHoursReq(item.assignment_id, { task_id: item.task_id, review_id: item.review_id!, decision: value }),
		onSuccess: refresh
	});
	const error = dispute.error ?? decision.error;
	return <>
		<div className={styles.card}>
			<Button
				type="link"
				className={styles.title}
				onClick={() => setOpen(true)}
			>
				{item.title} — {statuses[item.status]}
			</Button>

			<div className={styles.footer}>
				<span>{amount(item.planned)} ч</span>
				{item.can_dispute && (
					<Button
						size="small"
						onClick={() => { setOpen(true); setDisputing(true) }}
					>
						Оспорить часы
					</Button>
				)}
			</div>
		</div>
		<Modal title={item.title} open={open} onCancel={() => { setOpen(false); setDisputing(false) }} footer={null}>
			<Space orientation="vertical" className={styles.content}>
				<Tag>{statuses[item.status]}</Tag>
				<div className={styles.description}>{item.description || 'Описание работ не указано'}</div>
				<Link href={`/task/${item.task_id}`}>Открыть задачу</Link>
				<div>{item.user_name} · {item.role_in_task}</div>
				<div>Плановые часы: {amount(item.planned)} ч</div>
				{item.proposed !== null && <div>Оценка исполнителя: {amount(item.proposed)} ч</div>}
				{item.reason && <div className={styles.description}>Пояснение: {item.reason}</div>}
				{item.status !== 'accepted' && item.proposed !== null && item.project_hours !== null && <div>
					<div>Если часы будут приняты, проект «{item.project_name}»:</div>
					<div>Часы: {amount(item.project_hours)} → {amount(item.proposed_project_hours)} ч</div>
					<div>Оценка стоимости: {amount(item.project_budget)} → {amount(item.proposed_project_budget)}</div>
				</div>}
				{error && <Alert type="error" title={error.message} description="Обновите уведомления и повторите действие." />}
				{item.can_decide && <Space wrap>
					<Button type="primary" loading={decision.isPending} onClick={() => decision.mutate('accepted')}>Часы приняты</Button>
					{item.status !== 'meeting' && <Button disabled={decision.isPending} onClick={() => decision.mutate('meeting')}>Нужна совместная встреча</Button>}
				</Space>}
				{item.can_dispute && !disputing && <Button onClick={() => setDisputing(true)}>Оспорить часы</Button>}
				{item.can_dispute && disputing && <Form form={form} layout="vertical" initialValues={{ hours: Number(item.proposed ?? item.planned), reason: '' }} onFinish={(values) => dispute.mutate(values)}>
					<Form.Item label="Ваша оценка, ч" name="hours" rules={[{ required: true, message: 'Укажите часы' }]}><InputNumber min={0} max={9999.99} precision={2} /></Form.Item>
					<Form.Item label="Почему нужна другая оценка" name="reason" rules={[{ required: true, whitespace: true, message: 'Добавьте пояснение' }]}><Input.TextArea maxLength={10000} /></Form.Item>
					<Button htmlType="submit" type="primary" loading={dispute.isPending}>Отправить OWNER</Button>
				</Form>}
			</Space>
		</Modal>
	</>;
}
