'use client';

import { useContext, useEffect } from 'react';
import TaskLoading from '@/components/ui/task/widgets/TaskLoading';
import { TaskLoadingContext } from '../TaskLoadingContext';

/** Signals that the task list is loading while rendering its placeholder. */
export default function TaskResultsLoading({ view = 'board' }: { view?: 'board' | 'list' }) {
	const { beginLoading, endLoading } = useContext(TaskLoadingContext);
	useEffect(() => {
		beginLoading();
		return endLoading;
	}, [beginLoading, endLoading]);
	return <TaskLoading view={view} />;
}
