import { Suspense } from 'react';
import TaskList from '@/components/ui/task/widgets/TaskList/TaskList';
import TaskLoading from '@/components/ui/task/widgets/TaskLoading/TaskLoading';
import { toURLSearchParams } from '@/lib/toUrlSearchParams';

type SearchParams = Promise<Record<string, string | string[] | undefined>>;

export default async function ListAllTasksPage({
	searchParams
}: {
	searchParams: SearchParams;
}) {
	const params = await toURLSearchParams(searchParams);
	return (
		<Suspense
			key={params.toString()}
			fallback={
				<TaskLoading view={params.get('view') === 'list' ? 'list' : 'board'} />
			}
		>
			<TaskList searchParams={searchParams} />
		</Suspense>
	);
}
