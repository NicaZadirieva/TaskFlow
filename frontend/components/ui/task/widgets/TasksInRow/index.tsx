'use client';

import styles from './index.module.css';
import { Task } from '@/entities/task.interface';
import TaskRow from '../../entities/TaskRow';
import { User } from '@/entities/user.interface';
import { useQuery } from '@tanstack/react-query';
import getTasksClientReq from '@/api/requests/task/get_tasks/client/req';
import getClientUsersReq from '@/api/requests/user/get_users/client/get_users.req';
import GetCurrentUserResponse from '@/api/dto/user/get_current_user/GetCurrentUserResponse';
import { fromTaskOut } from '@/api/dto/task/get_tasks/mapper/fromTaskOut';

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
			<div className={styles.taskList}>
				{tasks.map((t) => (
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
