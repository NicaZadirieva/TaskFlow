'use client';

import { Card, Skeleton, Spin } from 'antd';
import cn from 'classnames';
import styles from './TaskLoading.module.css';

/** Shows placeholders while a task list or task details are loading. */
export default function TaskLoading({
	view = 'board'
}: {
	view?: 'board' | 'list' | 'details';
}) {
	const details = view === 'details';
	return (
		<section
			aria-busy="true"
			aria-label={details ? 'Загрузка задачи' : 'Загрузка задач'}
			className={styles.loading}
		>
			<div role="status" className={styles.status}>
				<Spin size="small" />
				<span>{details ? 'Загрузка задачи…' : 'Загрузка задач…'}</span>
			</div>
			<div aria-hidden="true">
				<Skeleton active paragraph={false} />
				<div
					className={cn(styles.grid, {
						[styles.list]: view === 'list',
						[styles.details]: details
					})}
				>
					{Array.from({ length: details ? 2 : 6 }, (_, index) => (
						<Card key={index}>
							<Skeleton active paragraph={{ rows: details ? 8 : 3 }} />
						</Card>
					))}
				</div>
			</div>
		</section>
	);
}
