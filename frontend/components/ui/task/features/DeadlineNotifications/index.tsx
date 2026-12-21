'use client';

import { BellOutlined } from '@ant-design/icons';
import { useQuery } from '@tanstack/react-query';
import { Alert, Badge, Button, Drawer, Empty, Spin } from 'antd';
import Link from 'next/link';
import { useState } from 'react';
import getDeadlineWarningsReq from '@/api/requests/task/get_deadline_warnings/client/req';
import getHoursNotificationsReq from '@/api/requests/executor/planned_hours/notifications/client/req';
import HoursNotification from '../HoursNotification';
import styles from './index.module.css';
import getOvertimeWarnings from '@/api/requests/task/get_overtime_warnings/client/req';
import getKnowledgeEvents from '@/api/requests/knowledge/get_events/client/req';
import KnowledgeEventNotification from '../KnowledgeEventNotification';
import getKnowledgeNotifications from '@/api/requests/knowledge/get_notifications/client/req';
import KnowledgeNotification from '../KnowledgeNotification';
import ProjectOvertimeNotification from '../ProjectOvertimeNotification';
import getNotifications from '@/api/requests/notifications/get_notifications/client/req';
import markNotificationRead from '@/api/requests/notifications/mark_read/client/req';
import type { Notification } from '@/entities/notification.interface';

function formatDeadline(value: string, timezone?: string) {
	const hasExplicitTimezone =
		value.endsWith('Z') || value.slice(10).includes('+') || value.slice(10).includes('-');
	return new Intl.DateTimeFormat('ru-RU', {
		day: '2-digit',
		month: '2-digit',
		year: 'numeric',
		hour: '2-digit',
		minute: '2-digit',
		timeZone: timezone || 'Europe/Moscow'
	}).format(new Date(hasExplicitTimezone ? value : `${value}Z`));
}

function getLatestNotifications(notifications: Notification[]) {
	const latestByKey = new Map<string, Notification>();
	for (const item of notifications) {
		const taskId = item.payload?.task_id;
		const key = [item.notification_type, item.project_id, taskId ?? ''].join(':');
		const current = latestByKey.get(key);
		const itemCreatedAt = Date.parse(item.created_at);
		const currentCreatedAt = current ? Date.parse(current.created_at) : -Infinity;
		if (!current || itemCreatedAt > currentCreatedAt) {
			latestByKey.set(key, item);
		}
	}
	return [...latestByKey.values()];
}

/** Displays live deadlines, estimate reviews, and project overtime for accessible tasks. */
export default function DeadlineNotifications() {
	const [open, setOpen] = useState(false);
	const events = useQuery({ queryKey: ['knowledge-events'], queryFn: getKnowledgeEvents, refetchInterval: 30000 });
	const knowledge = useQuery({ queryKey: ['knowledge-notifications'], queryFn: getKnowledgeNotifications, refetchInterval: 30000 });
	const overtime = useQuery({
		queryKey: ['overtime-warnings'],
		queryFn: getOvertimeWarnings,
		refetchInterval: 30000
	});
	const hours = useQuery({
		queryKey: ['hours-notifications'],
		queryFn: getHoursNotificationsReq,
		refetchInterval: 30000
	});
	const warnings = useQuery({
		queryKey: ['deadline-warnings'],
		queryFn: getDeadlineWarningsReq,
		refetchInterval: 30000
	});
	const stored = useQuery({
		queryKey: ['stored-notifications'],
		queryFn: getNotifications,
		refetchInterval: 30000
	});
	const latestStoredNotifications = getLatestNotifications(stored.data ?? []);
	const noNotifications =
		events.isSuccess && knowledge.isSuccess && warnings.isSuccess &&
		hours.isSuccess && overtime.isSuccess && stored.isSuccess &&
		events.data.length === 0 && knowledge.data.length === 0 &&
		warnings.data.length === 0 && hours.data.length === 0 &&
		overtime.data.length === 0 && stored.data.length === 0;
	return (
		<div className={styles.notifications}>
			<Badge
				count={
					(warnings.data?.length ?? 0) +
					(stored.data?.filter((item) => item.view_at === null && item.status === 'open').length ?? 0) +
					(hours.data?.length ?? 0) +
					(overtime.data?.length ?? 0) + (knowledge.data?.length ?? 0) + (events.data?.length ?? 0)
				}
				overflowCount={999}
			>
				<Button
					aria-label="Уведомления"
					icon={<BellOutlined />}
					onClick={() => {
						setOpen(true);
						void warnings.refetch();
						void stored.refetch();
						void hours.refetch();
						void overtime.refetch();
						void knowledge.refetch();
						void events.refetch();
					}}
				>
					Уведомления
				</Button>
			</Badge>
			<Drawer
				title="Уведомления"
				rootClassName={styles.drawer}
				classNames={{ body: styles.body }}
				open={open}
				onClose={() => setOpen(false)}
			>
				{events.isPending && <Spin aria-label="Загрузка событий знаний" />}
				{events.isError && <Alert type="error" title="Не удалось загрузить события знаний" action={<Button onClick={() => void events.refetch()}>Повторить</Button>} />}
				{knowledge.isError && <Alert type="error" title="Не удалось загрузить запросы знаний" action={<Button onClick={() => void knowledge.refetch()}>Повторить</Button>} />}
				{knowledge.isPending && <Spin aria-label="Загрузка запросов знаний" />}
				{warnings.isPending && <Spin aria-label="Загрузка уведомлений" />}
				{stored.isPending && <Spin aria-label="Загрузка сохранённых уведомлений" />}
				{stored.isError && <Alert type="error" title="Не удалось загрузить сохранённые уведомления" action={<Button onClick={() => void stored.refetch()}>Повторить</Button>} />}
				{warnings.isError && (
					<Alert
						type="error"
						title="Не удалось загрузить уведомления"
						action={
							<Button onClick={() => void warnings.refetch()}>Повторить</Button>
						}
					/>
				)}
				{hours.isPending && <Spin aria-label="Загрузка согласований часов" />}
				{overtime.isPending && (
					<Spin aria-label="Загрузка переработок проектов" />
				)}
				{overtime.isError && (
					<Alert
						type="error"
						title="Не удалось загрузить переработки проектов"
						action={
							<Button onClick={() => void overtime.refetch()}>Повторить</Button>
						}
					/>
				)}
				{hours.isError && (
					<Alert
						type="error"
						title="Не удалось загрузить согласования часов"
						action={
							<Button onClick={() => void hours.refetch()}>Повторить</Button>
						}
					/>
				)}
				{noNotifications && <Empty description="Нет уведомлений" />}
				<div className={styles.list}>
					{events.data?.map((item) => <KnowledgeEventNotification key={`event:${item.id}`} item={item} onOpen={() => setOpen(false)} />)}
					{knowledge.data?.map((item) => <KnowledgeNotification key={`${item.task_id}:${item.executor_id}`} item={item} onOpen={() => setOpen(false)} />)}
					{overtime.data?.map((warning) => (
						<ProjectOvertimeNotification
							key={warning.project_id}
							warning={warning}
							onOpen={() => setOpen(false)}
						/>
					))}
					{hours.data?.map((item) => (
						<HoursNotification key={item.assignment_id} item={item} />
					))}
					{warnings.data?.map((warning) => (
						<Alert
							key={`${warning.task_id}:${warning.kind ?? 'project_deadline'}`}
							type="warning"
							showIcon
							title={
								warning.kind === 'planned_hours'
									? 'Плановые часы не помещаются до дедлайна'
									: 'Задача выходит за срок проекта'
							}
							description={
								<div>
									<Link
										href={`/task/${warning.task_id}`}
										onClick={() => setOpen(false)}
									>
										{warning.title}
									</Link>
									<div>
										Срок задачи:{' '}
										{formatDeadline(warning.due_date, warning.timezone)}
									</div>
									{warning.project_deadline && (
										<div>
											Проект «{warning.project_name}»:{' '}
											{formatDeadline(warning.project_deadline, warning.timezone)}
										</div>
									)}
									{warning.kind === 'planned_hours' && (
										<>
											<div>
												План: {Number(warning.planned_hours).toFixed(2)} ч
											</div>
											<div>
												Осталось работы:{' '}
												{Number(warning.remaining_hours).toFixed(2)} ч
											</div>
											<div>
												До дедлайна:{' '}
												{Number(warning.available_hours).toFixed(2)} ч
											</div>
											{warning.expected_finish && (
												<div>
													Расчётное завершение:{' '}
														{formatDeadline(warning.expected_finish, warning.timezone)}
												</div>
											)}
										</>
									)}
								</div>
							}
						/>
					))}
					{latestStoredNotifications.map((item) => (
						<Alert
							key={`stored:${item.id}`}
							type={item.status === 'open' ? 'warning' : 'info'}
							showIcon
							message={item.title}
							description={
								<div>
									{item.notification_type === 'budget_overrun' && item.payload && (
										<div>
										План: {String(item.payload.planned_budget)}; бюджет: {String(item.payload.project_budget)}; превышение: {String(item.payload.overrun)}
									</div>
									)}
									{item.notification_type === 'work_overtime' && item.payload && (
										<div>Переработка: {String(item.payload.hours)} ч; стоимость: {String(item.payload.cost)}</div>
									)}
									{item.notification_type === 'task_deadline' && item.payload && (
										<div>
											Рекомендуемый срок:{' '}
											{typeof item.payload.recommended_deadline === 'string'
												? formatDeadline(
													item.payload.recommended_deadline,
													typeof item.payload.timezone === 'string'
														? item.payload.timezone
														: undefined
												)
												: 'не задан'}
										</div>
									)}
									{item.project_id && <Link href={`/projects/${item.project_id}`} onClick={() => { setOpen(false); void markNotificationRead(item.id); }}>Открыть проект</Link>}
									{item.view_at === null && <Button size="small" onClick={() => { void markNotificationRead(item.id).then(() => stored.refetch()); }}>Отметить прочитанным</Button>}
								</div>
							}
						/>
					))}
				</div>
			</Drawer>
		</div>
	);
}
