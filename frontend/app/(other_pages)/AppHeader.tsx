'use client';

import { Suspense } from 'react';
import { usePathname } from 'next/navigation';
import DeadlineNotifications from '@/components/ui/task/features/DeadlineNotifications';
import TaskHeaderControls from './TaskHeaderControls';
import TaskHeaderSkeleton from './TaskHeaderSkeleton';
import styles from './layout.module.css';

/** Renders the shared header with task controls only on the task list. */
export default function AppHeader() {
	const pathname = usePathname();
	return (
		<header className={styles.header} data-name="Header">
			{pathname === '/tasks' ? (
				<Suspense fallback={<TaskHeaderSkeleton />}>
					<TaskHeaderControls><DeadlineNotifications /></TaskHeaderControls>
				</Suspense>
			) : <DeadlineNotifications />}
		</header>
	);
}
