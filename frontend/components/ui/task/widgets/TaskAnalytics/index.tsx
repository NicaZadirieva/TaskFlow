'use client';

import { useQuery } from '@tanstack/react-query';
import { Alert, Button, Card, Skeleton, Statistic, Typography } from 'antd';
import Link from 'next/link';
import getTaskStatisticsReq from '@/api/requests/task/get_statistics/client/req';
import styles from './TaskAnalytics.module.css';
import OvertimeAnalytics from '../../entities/OvertimeAnalytics';

/** Displays live analytics for the selected project's accessible tasks. */
export default function TaskAnalytics({
	projectId,
	projectName = 'allProjects',
	projectBudget
}: {
	projectId: number;
	projectName?: string;
	projectBudget?: string | number | null;
}) {
	const statistics = useQuery({
		queryKey: ['tasks', 'statistics', projectId],
		queryFn: () => getTaskStatisticsReq(projectId),
		refetchOnMount: 'always',
		refetchInterval: 60000
	});
	if (statistics.isPending) {
		return <Skeleton active aria-label="Загрузка статистики" />;
	}
	if (statistics.isError) {
		return (
			<Alert
				type="error"
				title="Не удалось загрузить статистику"
				action={
					<Button onClick={() => void statistics.refetch()}>Повторить</Button>
				}
			/>
		);
	}
	const data = statistics.data;
	const budgetOverrun =
		projectBudget != null
			? Number(data.estimated_budget) - Number(projectBudget)
			: 0;
	return (
		<section aria-label="Аналитика задач" className={styles.layout}>
			<div className={styles.grid}>
				<Card
					title={
						<Link
							href={`/tasks?view=list&ids=${data.urgent_task_ids.join(',') || '0'}&reportProject=${encodeURIComponent(projectName)}&reportType=urgentTasks`}
						>
							Срочные задачи
						</Link>
					}
				>
					<Statistic title="Требуют внимания" value={data.urgent_tasks} />
					<Typography.Paragraph type="secondary" className={styles.hint}>
						Незавершённые задачи с высоким или критическим приоритетом.
					</Typography.Paragraph>
				</Card>
				<Card
					title={
						<Link
							href={`/tasks?view=list&ids=${data.overdue_task_ids.join(',') || '0'}&reportProject=${encodeURIComponent(projectName)}&reportType=overdueTasks`}
						>
							Просроченные задачи
						</Link>
					}
				>
					<Statistic title="Не завершены в срок" value={data.overdue_tasks} />
					<Typography.Paragraph type="secondary" className={styles.hint}>
						Срок выполнения уже прошёл, а задачи ещё не завершены.
					</Typography.Paragraph>
				</Card>
				<Card title="Бюджет и время">
					<div className={styles.totals}>
						<Statistic
							title="Плановый бюджет"
							value={Number(data.estimated_budget)}
							suffix="₽"
							precision={2}
							groupSeparator=" "
						/>
						<Statistic
							title="Фактические затраты"
							value={Number(data.actual_budget)}
							suffix="₽"
							precision={2}
							groupSeparator=" "
						/>
						<Statistic
							title="Запланировано времени"
							value={Number(data.estimated_hours)}
							suffix="ч"
							precision={2}
							groupSeparator=" "
						/>
						<Statistic
							title="Потрачено времени"
							value={Number(data.actual_hours)}
							suffix="ч"
							precision={2}
							groupSeparator=" "
						/>
					</div>
					<Typography.Paragraph type="secondary" className={styles.hint}>
						По задачам выбранного проекта, включая завершённые. Фактические
						затраты рассчитаны по часам и ставкам исполнителей.
					</Typography.Paragraph>
					{budgetOverrun > 0 && (
						<Typography.Paragraph type="danger" className={styles.hint}>
							План задач превышает бюджет проекта на{' '}
							{budgetOverrun.toLocaleString('ru-RU', {
								maximumFractionDigits: 2
							})}{' '}
							₽.
						</Typography.Paragraph>
					)}
				</Card>
			</div>
			{data.overtime && (
				<OvertimeAnalytics
					data={data.overtime}
					projectName={projectName}
					rule={data.overtime_rule}
				/>
			)}
		</section>
	);
}
