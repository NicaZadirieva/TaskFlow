'use client';

import type { TenantRole } from '@/api/types/user.types';
import type { ExecutorShortOut } from '@/api/dto/task/get_tasks/ExecutorShortOut';
import type GithubLabelOut from '@/api/dto/github_label/get_all/GithubLabelOut';
import { useTaskFilters } from '@/hooks/useTaskFilters';
import TaskListControls from '@/components/ui/task/entities/TaskListControls';
import PriorityTaskFilter from '@/components/ui/task/entities/PriorityTaskFilter';
import StatusTaskFilter from '@/components/ui/task/entities/StatusTaskFilter';
import TagsFilter from '@/components/ui/task/entities/TagsFilter';
import AssigneesFilter from '@/components/ui/task/entities/AssigneesFilter';
import DeadlineFilter from '@/components/ui/task/entities/DeadlineFilter';
import styles from './layout.module.css';
import { useContext } from 'react';
import { TaskLoadingContext } from '../TaskLoadingContext';
import SkeletonSlot from '@/components/ui/shared/SkeletonSlot';

/** Keeps URL-backed task filters available for the active list. */
export default function TaskFilters({ role, assignees, tags }: {
	role: TenantRole;
	assignees: ExecutorShortOut[];
	tags: GithubLabelOut[];
}) {
	const { filters } = useTaskFilters();
	const { loading } = useContext(TaskLoadingContext);
	return (
		<div className={styles.filters} data-name="Filters" aria-busy={loading}>
			<TaskListControls variant="filters" loading={loading}>
				{filters.ids === undefined && (
					<>
						<SkeletonSlot loading={loading}><PriorityTaskFilter /></SkeletonSlot>
						<SkeletonSlot loading={loading}><StatusTaskFilter role={role} /></SkeletonSlot>
						<SkeletonSlot loading={loading}><TagsFilter initialData={tags} /></SkeletonSlot>
						<SkeletonSlot loading={loading}><AssigneesFilter initialData={assignees} /></SkeletonSlot>
						<SkeletonSlot loading={loading}><DeadlineFilter /></SkeletonSlot>
					</>
				)}
			</TaskListControls>
		</div>
	);
}
