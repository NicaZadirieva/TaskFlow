'use client';

import styles from './index.module.css';
import { Task } from '@/entities/task.interface';
import TaskRow from '../../features/TaskRow';
import { User } from '@/entities/user.interface';
import { useQuery } from '@tanstack/react-query';
import getTasksClientReq from '@/api/requests/task/get_tasks/client/req';
import getClientUsersReq from '@/api/requests/user/get_users/client/get_users.req';
import GetCurrentUserResponse from '@/api/dto/user/get_current_user/GetCurrentUserResponse';
import { fromTaskOut } from '@/api/dto/task/get_tasks/mapper/fromTaskOut';
import { visibleTasks } from '@/utils/visibleTasks';
import { TenantRole } from '@/api/types/user.types';
import ClientTaskNotice from '../../../shared/ClientTaskNotice';
import { Empty } from 'antd';
import TaskExport from '../../features/TaskExport';
import React from 'react';
import { DividerWithMargins } from '@/components/ui/shared';

export default function TasksInRow({
	currentUser,
	initialTasks,
	initialUsers,
	search
}: {
	currentUser: GetCurrentUserResponse;
	initialTasks: Task[];
	initialUsers: User[];
	search: string;
}) {
	const { data: tasks = [] } = useQuery({
		queryKey: ['tasks', search],
		gcTime: Infinity,
		refetchOnMount: true,
		queryFn: () =>
			getTasksClientReq(search ? new URLSearchParams(search) : undefined).then(
				(d) => d.items.map(fromTaskOut)
			),
		initialData: initialTasks,
		refetchInterval: 5_000,
		refetchIntervalInBackground: false
	});
	const { data: users = [] } = useQuery({
		queryKey: ['users'],
		queryFn: () => getClientUsersReq().then((d) => d.users),
		initialData: initialUsers,
		staleTime: 5 * 60_000,
		refetchOnWindowFocus: false
	});
	return (
		<>
			<TaskExport
				tasks={visibleTasks(tasks, currentUser.role)}
				search={search}
			/>
			<DividerWithMargins/>
			{currentUser.role === TenantRole.CLIENT && <ClientTaskNotice />}
			{visibleTasks(tasks, currentUser.role).length === 0 && (
				<Empty description="Задачи не найдены. Попробуйте изменить фильтры." />
			)}
			<div className={styles.taskList}>
				{visibleTasks(tasks, currentUser.role).map((t) => (
					<TaskRow
						key={t.id}
						task={t}
						users={users}
						currentUser={currentUser}
					/>
				))}
			</div>
		</>
	);
}
