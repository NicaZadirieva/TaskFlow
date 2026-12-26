import { Suspense } from 'react';
import getTasksServerReq from '@/api/requests/task/get_tasks/server/req';

import DeadlineFilter from '../../entities/DeadlineFilter';
import PriorityTaskFilter from '../../entities/PriorityTaskFilter';
import StatusTaskFilter from '../../entities/StatusTaskFilter';
import TasksInKanban from '../../entities/TasksInKanban';
import TasksInRow from '../../entities/TasksInRow';
import TasksInDragDrop from '../../entities/TasksInDragDrop';
import AssigneesFilter from '@/components/ui/task/entities/AssigneesFilter';
import TagsFilter from '@/components/ui/task/entities/TagsFilter';

import getAssigneeFiltersServerReq from '@/api/requests/task/get_assignee_filters/server/get.req';
import getTagsFilterServerReq from '@/api/requests/task/get_tags_filter/server/get.req';
import getUsersServerReq from '@/api/requests/user/get_users/server/get_users.req';
import { filtersToSearchParams, parseFilters } from '@/lib/taskFiltersUrl';
import { toURLSearchParams } from '@/lib/toUrlSearchParams';
import styles from './TaskList.module.css';
import getCurrentUserServerReq from '@/api/requests/user/get_current_user/server/get_current_user.req';
import { fromTaskOut } from '@/api/dto/task/get_tasks/mapper/fromTaskOut';
import TaskListControls from '@/components/ui/task/entities/TaskListControls';

type SearchParams = Promise<Record<string, string | string[] | undefined>>;

/** Loads the task list and its role-aware controls on the server. */
export default async function TaskList({
	searchParams
}: {
	searchParams: SearchParams;
}) {
	const sp = await toURLSearchParams(searchParams);
	const filters = parseFilters(sp);

	const [tasks, userData, assignees, tags] = await Promise.all([
		getTasksServerReq(filtersToSearchParams(filters)),
		getUsersServerReq().catch((e) => {
			// Справочник не критичен: клиентские представления повторят запрос.
			console.error('[ListAllTasksPage] users fetch failed', e);
			return { users: [] };
		}),
		getAssigneeFiltersServerReq().catch(() => []),
		getTagsFilterServerReq().catch(() => [])
	]);

	if (!tasks) {
		return null;
	}
	const mappedTasks = tasks.items.map(fromTaskOut);
	const currentUser = await getCurrentUserServerReq();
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
		<div className={styles.page}>
			<Suspense fallback={null}>
				<TaskListControls total={tasks.total} className={styles.controls}>
					{filters.ids === undefined && (
						<>
							<PriorityTaskFilter />
							<StatusTaskFilter role={currentUser.role} />
							{tags && <TagsFilter initialData={tags} />}
							{assignees && <AssigneesFilter initialData={assignees} />}
							<DeadlineFilter />
						</>
					)}
				</TaskListControls>
			</Suspense>

			<TasksView
				currentUser={currentUser}
				initialTasks={mappedTasks}
				initialUsers={userData.users}
				search={search.toString()}
			/>
		</div>
	);
}
