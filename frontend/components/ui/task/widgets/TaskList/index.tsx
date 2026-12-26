import getTasksServerReq from '@/api/requests/task/get_tasks/server/req';

import TasksInKanban from '../../entities/TasksInKanban';
import TasksInRow from '../../entities/TasksInRow';
import TasksInDragDrop from '../../entities/TasksInDragDrop';
import getUsersServerReq from '@/api/requests/user/get_users/server/get_users.req';
import { filtersToSearchParams, parseFilters } from '@/lib/taskFiltersUrl';
import { toURLSearchParams } from '@/lib/toUrlSearchParams';
import getCurrentUserServerReq from '@/api/requests/user/get_current_user/server/get_current_user.req';
import { fromTaskOut } from '@/api/dto/task/get_tasks/mapper/fromTaskOut';

type SearchParams = Promise<Record<string, string | string[] | undefined>>;

/** Loads the filtered task list and role-aware view on the server. */
export default async function TaskList({
	searchParams
}: {
	searchParams: SearchParams;
}) {
	const sp = await toURLSearchParams(searchParams);
	const filters = parseFilters(sp);

	const [tasks, userData, currentUser] = await Promise.all([
		getTasksServerReq(filtersToSearchParams(filters)),
		getUsersServerReq().catch((e) => {
			// Справочник не критичен: клиентские представления повторят запрос.
			console.error('[ListAllTasksPage] users fetch failed', e);
			return { users: [] };
		}),
		getCurrentUserServerReq()
	]);

	if (!tasks) {
		return null;
	}
	const mappedTasks = tasks.items.map(fromTaskOut);
	let TasksView = TasksInKanban;
	if (sp.get('view') === 'list') {
		TasksView = TasksInRow;
	} else if (sp.get('view') === 'drag') {
		TasksView = TasksInDragDrop;
	}
	const search = filtersToSearchParams(filters);
	if (filters.ids !== undefined) {
		for (const key of ['reportProject', 'reportType']) {
			const value = sp.get(key);
			if (value) {
				search.set(key, value);
			}
		}
	}

	return (
		<TasksView
			currentUser={currentUser}
			initialTasks={mappedTasks}
			initialUsers={userData.users}
			search={search.toString()}
		/>
	);
}
