'use client';

import { useCallback, useMemo, useState } from 'react';
import { Card, message } from 'antd';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { useRouter } from 'next/navigation';
import dayjs from 'dayjs';
import { createTaskReq } from '@/api/requests';
import { toCreateTaskRequest } from '@/api/dto/task/create/mapper/toCreateTaskRequest';
import getClientUsersReq from '@/api/requests/user/get_users/client/get_users.req';
import type { Executor } from '@/entities/executor.interface';
import type {
	NewTask,
	TaskWithoutAssignees,
	TaskWithoutCreatedBy
} from '@/utils/types';

import styles from './index.module.css';

import type { TaskCreatorProps } from './TaskCreatorProps';
import DraftAssigneeDialogs from '../../../assignees/features/DraftAssigneeDialogs';
import TaskAssignees from '../../../assignees/features/TaskAssignees';
import { TaskNote } from '../../../shared';
import TaskReferenceMetrics from '../../features/TaskReferenceMetrics';
import TaskAssigneeMetrics from '../../features/TaskAssigneeMetrics';
import TaskHeader from '../../features/TaskHeader';
import EditTaskForm from '../../features/EditTaskForm';
import FitEstimate from '../../features/FitEstimate';

const createEmptyTask = (): TaskWithoutAssignees => ({
	title: '',
	description: '',
	status: 'OPEN',
	priority: 'medium',
	due_date: new Date(),
	overdueDays: 0,
	hours: { fact: 0, planned: 0 },
	budget: { fact: 0, planned: 0 },
	executorsHours: { fact: 0, planned: 0 },
	executorsBudget: { fact: 0, planned: 0 },
	tags: [],
	task_images: [],
	note: undefined,
	created_at: new Date()
});

export default function TaskCreator({
	tagsOptions,
	initialUsers,
	projectOptions,
	fixedProjectId,
	canAssign = false,
	onCreated,
	onCancel
}: TaskCreatorProps) {
	const queryClient = useQueryClient();
	const router = useRouter();

	const [removing, setRemoving] = useState<Executor | null>(null);
	const [adding, setAdding] = useState(false);

	const [task, updateTask] = useState<TaskWithoutAssignees>(() => ({
		...createEmptyTask(),
		project_id: fixedProjectId
	}));

	const [assignees, setAssignees] = useState<Executor[]>([]);

	const { data: users = [] } = useQuery({
		queryKey: ['users'],
		queryFn: () => getClientUsersReq().then((d) => d.users),
		initialData: initialUsers,
		staleTime: 5 * 60_000,
		refetchOnWindowFocus: false
	});

	const [lastRemoved, setLastRemoved] = useState<{
		assignee: Executor;
		index: number;
	} | null>(null);

	const saveTaskMutation = useMutation({
		mutationFn: (patch: TaskWithoutCreatedBy | NewTask) => {
			const nextTask: TaskWithoutCreatedBy | NewTask = {
				...task,
				...patch,
				...(fixedProjectId != null ? { project_id: fixedProjectId } : {})
			};
			return createTaskReq(toCreateTaskRequest(nextTask));
		},

		onSuccess: () => {
			queryClient.invalidateQueries({ queryKey: ['tasks'] });
			queryClient.invalidateQueries({ queryKey: ['filter-tags'] });

			message.success('Задача создана');

			if (onCreated) {
				onCreated();
			} else {
				router.push('/tasks');
			}
		}
	});

	const saveTask = useCallback(
		(patch: TaskWithoutCreatedBy | NewTask) =>
			saveTaskMutation.mutateAsync(patch).then(() => undefined),
		[saveTaskMutation]
	);

	const removeAssignee = (removed: Executor) => {
		setAssignees((prev) => {
			const index = prev.findIndex((a) => a.user_id === removed.user_id);
			if (index === -1) {
				return prev;
			}

			setLastRemoved({ assignee: removed, index });
			return prev.filter((a) => a.user_id !== removed.user_id);
		});

		setRemoving(null);
		message.success('Исполнитель удалён');
	};

	const undoRemove = () => {
		if (!lastRemoved) {
			return;
		}

		setAssignees((prev) => {
			const next = [...prev];
			next.splice(lastRemoved.index, 0, lastRemoved.assignee);
			return next;
		});

		setLastRemoved(null);
		message.info('Удаление отменено');
	};

	const addAssignee = (assignee: Executor) => {
		setAssignees((prev) => {
			const exists = prev.some((a) => a.user_id === assignee.user_id);
			if (exists) {
				return prev;
			}
			return [...prev, assignee];
		});

		setAdding(false);
		message.success('Исполнитель добавлен');
	};

	const overdueDays = useMemo(() => {
		if (!task.due_date) {
			return 0;
		}

		const doneStatuses = ['DONE', 'CLOSED', 'COMPLETED'];
		if (doneStatuses.includes(task.status)) {
			return 0;
		}

		const today = dayjs().startOf('day');
		const dueDate = dayjs(task.due_date).startOf('day');

		if (!dueDate.isBefore(today)) {
			return 0;
		}
		return today.diff(dueDate, 'day');
	}, [task.due_date, task.status]);

	const taskForForm = useMemo<NewTask>(
		() => ({ ...task, assignees }),
		[task, assignees]
	);

	return (
		<>
			<TaskHeader
				title={task.title}
				description={task.description}
				status={task.status}
				priority={task.priority}
				tags={task.tags}
			/>
			<div className={styles.grid}>
				<EditTaskForm
					projectOptions={fixedProjectId == null ? projectOptions : undefined}
					onCancel={onCancel}
					tagsOptions={tagsOptions}
					task={{ ...taskForForm }}
					updateTask={(patch) => updateTask((prev) => ({ ...prev, ...patch }))}
					saveTask={saveTask}
				/>
				<div className={styles.right}>
					<Card
						title={'Эталонные значения для планирования'}
						className={styles.card}
					>
						<TaskReferenceMetrics task={task} overdueDays={overdueDays} />
					</Card>

					<Card
						className={styles.card}
						title={'Запланированные значения (без сохранения)'}
					>
						<TaskAssigneeMetrics
							task={task}
							assignees={assignees}
							overdueDays={overdueDays}
						/>
						<TaskAssignees
							assignees={assignees}
							undoRemove={() => undoRemove()}
							showAssigneeAddModal={() => setAdding(true)}
							showAssigneeRemoveModal={setRemoving}
						/>
						{canAssign && (
							<FitEstimate
								projectId={task.project_id}
								hours={task.hours.planned}
								budget={task.budget.planned}
								assignees={assignees}
								disabled={saveTaskMutation.isPending}
								onApply={(additions) => {
									setAssignees((current) => [...current, ...additions]);
									setLastRemoved(null);
								}}
							/>
						)}
					</Card>

					{task.note && <TaskNote note={task.note} />}
				</div>
			</div>

			<DraftAssigneeDialogs
				projectId={task.project_id}
				adding={adding}
				setAdding={setAdding}
				removing={removing}
				setRemoving={setRemoving}
				addAssignee={addAssignee}
				removeAssignee={removeAssignee}
				users={users}
			/>
		</>
	);
}
