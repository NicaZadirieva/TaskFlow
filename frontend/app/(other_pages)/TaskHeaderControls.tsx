'use client';

import { useQuery } from '@tanstack/react-query';
import { useSearchParams } from 'next/navigation';
import { useContext, type ReactNode } from 'react';
import getTasksClientReq from '@/api/requests/task/get_tasks/client/req';
import TaskListControls from '@/components/ui/task/entities/TaskListControls';
import { useTaskFilters } from '@/hooks/useTaskFilters';
import { filtersToSearchParams } from '@/lib/taskFiltersUrl';
import { TaskLoadingContext } from './TaskLoadingContext';

/** Displays task navigation and pagination in the persistent application header. */
export default function TaskHeaderControls({ children }: { children: ReactNode }) {
	const { filters } = useTaskFilters();
	const { loading } = useContext(TaskLoadingContext);
	const searchParams = useSearchParams();
	const params = filtersToSearchParams(filters);
	if (filters.ids !== undefined) {
		for (const key of ['reportProject', 'reportType']) {
			const value = searchParams.get(key);
			if (value) {
				params.set(key, value);
			}
		}
	}
	const search = params.toString();
	const { data, isPending, isPlaceholderData } = useQuery({
		queryKey: ['task-header-total', search],
		queryFn: () => getTasksClientReq(search ? new URLSearchParams(search) : undefined),
		placeholderData: (previous) => previous,
		refetchInterval: 5000,
		refetchIntervalInBackground: false
	});
	return <TaskListControls variant="header" total={data?.total ?? 0} headerActions={children} loading={isPending || isPlaceholderData || loading} />;
}
