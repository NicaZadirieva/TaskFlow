'use client';

import { Skeleton } from 'antd';
import styles from './layout.module.css';

/** Reserves the header controls' space while task results are loading. */
export default function TaskHeaderSkeleton() {
	return (
		<div className={styles.headerSkeleton} role="status" aria-label="Загрузка шапки задач">
			<div className={styles.skeletonGroup}>
				<Skeleton.Input active className={styles.skeletonSearch} />
				<div className={styles.skeletonViews} data-name="Segmented">
					<Skeleton.Button active className={styles.skeletonBoard} />
					<Skeleton.Button active className={styles.skeletonList} />
					<Skeleton.Button active className={styles.skeletonDrag} />
				</div>
			</div>
			<div className={styles.skeletonGroup}>
				<Skeleton.Button active className={styles.skeletonNotifications} />
				<div className={styles.skeletonDivider} aria-hidden="true" />
				<div className={styles.skeletonPages} data-name="Pagination">
					<Skeleton.Button active className={styles.skeletonPage} />
					<Skeleton.Button active className={styles.skeletonPage} />
					<Skeleton.Button active className={styles.skeletonPage} />
					<Skeleton.Button active className={styles.skeletonPageSize} />
				</div>
			</div>
		</div>
	);
}
