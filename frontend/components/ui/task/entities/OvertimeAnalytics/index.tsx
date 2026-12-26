'use client';

import { Card, Statistic, Table, Typography } from 'antd';
import Link from 'next/link';
import type { TaskStatistics } from '@/api/requests/task/get_statistics/types';
import styles from './index.module.css';

function describeApplicationOrder(order: 'daily' | 'cumulative'): string {
	if (order === 'cumulative') {
		return 'порог накапливается за задачу';
	}
	return 'порог сбрасывается каждый местный день';
}

function describeRule(
	rule: TaskStatistics['overtime_rule'],
	members: NonNullable<TaskStatistics['overtime']>['members']
): string | null {
	if (!rule || rule.specialists.length === 0) {
		return null;
	}
	const details = rule.specialists.map((specialist) => {
		const member = members.find((item) => item.user_id === specialist.user_id);
		const name = member?.name ?? `ID ${specialist.user_id}`;
		return `${name}: порог ${Number(specialist.threshold_hours)} ч, коэффициент за первые часы ×${Number(specialist.first_hours_coefficient)}, за последующие ×${Number(specialist.subsequent_hours_coefficient)}; ${describeApplicationOrder(specialist.application_order)}`;
	});
	return `Индивидуальные правила специалистов: ${details.join('; ')}.`;
}

/** Shows overtime costs per current specialist and assignments per team participant. */
export default function OvertimeAnalytics({
	data,
	projectName = 'allProjects',
	rule
}: {
	data: NonNullable<TaskStatistics['overtime']>;
	projectName?: string;
	rule?: TaskStatistics['overtime_rule'];
}) {
	const ruleDescription = describeRule(rule, data.members);
	return (
		<Card title="Переработки команды">
			{ruleDescription && (
				<Typography.Paragraph>{ruleDescription}</Typography.Paragraph>
			)}
			<Statistic
				title="Назначений с переработкой на участника"
				value={Number(data.indicator)}
				precision={2}
			/>
			<Typography.Paragraph>
				{data.assignments} назначений с переработкой / {data.participants}{' '}
				текущих исполнителей.
			</Typography.Paragraph>
			<Typography.Paragraph type="secondary">
				Рост показателя может указывать на сложность задач и ошибки оценки.
				Учитываются текущие назначения выбранного проекта; дневная норма
				суммирует работу специалиста во всех задачах.
			</Typography.Paragraph>
			<Table
				rowKey="user_id"
				pagination={false}
				scroll={{ x: true }}
				dataSource={data.members}
				columns={[
					{
						title: 'Специалист',
						dataIndex: 'name',
						render: (
							name: string,
							member: NonNullable<TaskStatistics['overtime']>['members'][number]
						) => (
							<Link
								href={`/tasks?view=list&ids=${member.task_ids?.join(',') || '0'}&reportProject=${encodeURIComponent(projectName)}&reportType=overtimeTasks`}
							>
								{name}
							</Link>
						)
					},
					{ title: 'Часы переработки', dataIndex: 'hours' },
					{ title: 'Стоимость, ₽', dataIndex: 'cost' },
					{ title: 'Назначений с переработкой', dataIndex: 'assignments' }
				]}
			/>
			<Statistic
				title="Общая стоимость переработок"
				className={styles.total}
				value={data.members.reduce(
					(sum, member) => sum + Number(member.cost),
					0
				)}
				precision={2}
				groupSeparator=" "
				suffix="₽"
			/>
			<Typography.Paragraph type="secondary">
				Стоимость по ставке назначения на момент записи. Старые записи без
				местного времени начала не включены.
			</Typography.Paragraph>
		</Card>
	);
}
