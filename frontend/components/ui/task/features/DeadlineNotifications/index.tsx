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
	return (
		<div className={styles.notifications}>
			<Badge
				count={
					(warnings.data?.length ?? 0) +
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
				{events.isSuccess && events.data.length === 0 && knowledge.isSuccess && knowledge.data.length === 0 && warnings.isSuccess &&
					hours.isSuccess &&
					overtime.isSuccess &&
					warnings.data.length === 0 &&
					hours.data.length === 0 &&
					overtime.data.length === 0 && <Empty description="Нет уведомлений" />}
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
										{new Date(warning.due_date).toLocaleString('ru-RU')}
									</div>
									{warning.project_deadline && (
										<div>
											Проект «{warning.project_name}»:{' '}
											{new Date(warning.project_deadline).toLocaleString(
												'ru-RU'
											)}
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
													{new Date(warning.expected_finish).toLocaleString(
														'ru-RU'
													)}
												</div>
											)}
										</>
									)}
								</div>
							}
						/>
					))}
				</div>
			</Drawer>
		</div>
	);
}
