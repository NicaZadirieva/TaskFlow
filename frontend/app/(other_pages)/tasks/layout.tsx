import { Suspense, type ReactNode } from 'react';
import getCurrentUserServerReq from '@/api/requests/user/get_current_user/server/get_current_user.req';
import getAssigneeFiltersServerReq from '@/api/requests/task/get_assignee_filters/server/get.req';
import getTagsFilterServerReq from '@/api/requests/task/get_tags_filter/server/get.req';
import TaskFilters from './TaskFilters';
import TaskFiltersSkeleton from './TaskFiltersSkeleton';
import styles from './layout.module.css';

/** Keeps task filters and the page shell mounted while task results change. */
export default async function TasksLayout({ children }: { children: ReactNode }) {
	const [currentUser, assignees, tags] = await Promise.all([
		getCurrentUserServerReq(),
		getAssigneeFiltersServerReq().catch(() => []),
		getTagsFilterServerReq().catch(() => [])
	]);
	return (
		<div className={styles.content} data-name="Content">
			<Suspense fallback={<TaskFiltersSkeleton />}>
				<TaskFilters role={currentUser.role} assignees={assignees} tags={tags} />
			</Suspense>
			{children}
		</div>
	);
}
