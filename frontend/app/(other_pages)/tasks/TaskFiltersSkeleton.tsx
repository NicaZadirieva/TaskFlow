'use client';

import { Skeleton } from 'antd';
import styles from './layout.module.css';

/** Reserves space for each filter while the task list is loading. */
export default function TaskFiltersSkeleton({ compact = false }: { compact?: boolean }) {
	return (
		<div className={styles.filtersSkeleton} role="status" aria-label="Загрузка фильтров задач" data-name="Filters">
			{!compact && (
				<>
					<Skeleton.Button active className={styles.priority} />
					<Skeleton.Button active className={styles.status} />
					<Skeleton.Button active className={styles.tags} />
					<Skeleton.Button active className={styles.assignees} />
					<Skeleton.Button active className={styles.deadline} />
				</>
			)}
			<Skeleton.Button active className={styles.sortBy} />
			<Skeleton.Button active className={styles.sortOrder} />
			<Skeleton.Button active className={styles.reset} />
		</div>
	);
}
