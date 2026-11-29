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

/** Displays live deadline warnings and estimate reviews for accessible tasks. */
export default function DeadlineNotifications() {
	const [open, setOpen] = useState(false);
	const hours = useQuery({ queryKey: ['hours-notifications'], queryFn: getHoursNotificationsReq, refetchInterval: 30000 });
	const warnings = useQuery({
		queryKey: ['deadline-warnings'],
		queryFn: getDeadlineWarningsReq,
		refetchInterval: 30000
	});
	return (
		<div className={styles.notifications}>
			<Badge count={(warnings.data?.length ?? 0) + (hours.data?.length ?? 0)} overflowCount={999}>
				<Button aria-label="Уведомления" icon={<BellOutlined />} onClick={() => {
					setOpen(true);
					void warnings.refetch();
					void hours.refetch();
				}}>
					Уведомления
				</Button>
			</Badge>
			<Drawer title="Уведомления" rootClassName={styles.drawer} classNames={{ body: styles.body }} open={open} onClose={() => setOpen(false)}>
				{warnings.isPending && <Spin aria-label="Загрузка уведомлений" />}
				{warnings.isError && <Alert type="error" title="Не удалось загрузить уведомления" action={<Button onClick={() => void warnings.refetch()}>Повторить</Button>} />}
				{hours.isPending && <Spin aria-label="Загрузка согласований часов" />}
				{hours.isError && <Alert type="error" title="Не удалось загрузить согласования часов" action={<Button onClick={() => void hours.refetch()}>Повторить</Button>} />}
				{warnings.isSuccess && hours.isSuccess && warnings.data.length === 0 && hours.data.length === 0 && <Empty description="Нет уведомлений" />}
				<div className={styles.list}>
					{hours.data?.map((item) => <HoursNotification key={item.assignment_id} item={item} />)}
					{warnings.data?.map((warning) => (
						<Alert key={`${warning.task_id}:${warning.kind ?? 'project_deadline'}`} type="warning" showIcon title={warning.kind === 'planned_hours' ? 'Плановые часы не помещаются до дедлайна' : 'Задача выходит за срок проекта'} description={
							<div>
								<Link href={`/task/${warning.task_id}`} onClick={() => setOpen(false)}>{warning.title}</Link>
								<div>Срок задачи: {new Date(warning.due_date).toLocaleString('ru-RU')}</div>
								{warning.project_deadline && <div>Проект «{warning.project_name}»: {new Date(warning.project_deadline).toLocaleString('ru-RU')}</div>}
								{warning.kind === 'planned_hours' && <>
									<div>План: {Number(warning.planned_hours).toFixed(2)} ч</div>
									<div>Осталось работы: {Number(warning.remaining_hours).toFixed(2)} ч</div>
									<div>До дедлайна: {Number(warning.available_hours).toFixed(2)} ч</div>
									{warning.expected_finish && <div>Расчётное завершение: {new Date(warning.expected_finish).toLocaleString('ru-RU')}</div>}
								</>}
							</div>
						} />
					))}
				</div>
			</Drawer>
		</div>
	);
}
