'use client';

import { useCallback, useMemo, useState } from 'react';
import { Card, Select, message } from 'antd';
import updateTaskStatus from '@/api/requests/task/update_status/client/req';
import { useRouter } from 'next/navigation';
import dayjs from 'dayjs';
import updateTaskRequest from '@/api/requests/task/update_task/client/req';
import type { Executor } from '@/entities/executor.interface';

import TaskDetails from '../../features/TaskDetails';
import TaskActivity from '../../features/TaskActivity';

import styles from './index.module.css';

import type { Task } from '@/entities/task.interface';
import DraftAssigneeDialogs from '../../../assignees/features/DraftAssigneeDialogs';
import TaskAssignees from '../../../assignees/features/TaskAssignees';
import { TaskNote } from '../../../shared';
import TaskReferenceMetrics from '../../features/TaskReferenceMetrics';
import TaskAssigneeMetrics from '../../features/TaskAssigneeMetrics';
import TaskHeader from '../../features/TaskHeader';
import EditTaskForm from '../../features/EditTaskForm';
import FitEstimate from '../../features/FitEstimate';
import { User } from '@/entities/user.interface';

export default function TaskEditor({
	task,
	draftScope,
	canEdit,
	canChangeStatus = false,
	users
}: {
	task: Task;
	draftScope?: string;
	canEdit: boolean;
	canChangeStatus?: boolean;
	users: User[];
}) {
	const router = useRouter();
	const [version, setVersion] = useState(task.version);
	const [saving, setSaving] = useState(false);
	const saveTask = async (updated: Task) => {
		if (version == null) {
			throw new Error('Не удалось определить версию задачи');
		}
		setSaving(true);
		try {
			const nextVersion = await updateTaskRequest(updated, version);
			setVersion(nextVersion);
			message.success('Задача сохранена');
			router.refresh();
		} finally {
			setSaving(false);
		}
	};
	const [removing, setRemoving] = useState<Executor | null>(null);
	const [adding, setAdding] = useState(false);

	const [editedTask, updateEditedTask] = useState<Task>(task);

	const [lastRemoved, setLastRemoved] = useState<{
		assignee: Executor;
		index: number;
	} | null>(null);

	const updateTask = useCallback((patch: Partial<Task>) => {
		updateEditedTask((prev) => ({ ...prev, ...patch }));
	}, []);

	const removeAssignee = (removed: Executor) => {
		updateEditedTask((prev) => {
			const index = prev.assignees.findIndex((a) => a.id === removed.id);
			if (index === -1) {
				return prev;
			}

			setLastRemoved({ assignee: removed, index });

			return {
				...prev,
				assignees: prev.assignees.filter((a) => a.id !== removed.id)
			};
		});

		setRemoving(null);
		message.success('Исполнитель удалён');
	};

	const undoRemove = () => {
		if (!lastRemoved) {
			return;
		}

		updateEditedTask((prev) => {
			const next = [...prev.assignees];
			next.splice(lastRemoved.index, 0, lastRemoved.assignee);
			return { ...prev, assignees: next };
		});

		setLastRemoved(null);
		message.info('Удаление отменено');
	};

	const addAssignee = (assignee: Executor) => {
		updateEditedTask((prev) => {
			const exists = prev.assignees.some((a) => a.id === assignee.id);
			if (exists) {
				return prev;
			}

			return { ...prev, assignees: [...prev.assignees, assignee] };
		});

		setAdding(false);
		message.success('Исполнитель добавлен');
	};

	const overdueDays = useMemo(() => {
		if (!editedTask.dueDate) {
			return 0;
		}

		const doneStatuses = ['DONE', 'CLOSED', 'COMPLETED'];
		if (doneStatuses.includes(editedTask.status)) {
			return 0;
		}

		const today = dayjs().startOf('day');
		const dueDate = dayjs(editedTask.dueDate).startOf('day');

		if (!dueDate.isBefore(today)) {
			return 0;
		}

		return today.diff(dueDate, 'day');
	}, [editedTask.dueDate, editedTask.status]);

	return (
		<>
			<TaskHeader {...editedTask} />
			{canChangeStatus && task.status === 'OPEN' && (
				<Select
					aria-label="Изменить статус задачи"
					placeholder="Изменить статус задачи"
					disabled={saving || version == null}
					loading={saving}
					options={[
						{ value: 'IN_PROGRESS', label: 'В работе' },
						{ value: 'DONE', label: 'Завершена' },
						{ value: 'BACKLOG', label: 'Бэклог' }
					]}
					onChange={async (status: 'IN_PROGRESS' | 'DONE' | 'BACKLOG') => {
						if (version == null || saving) {
							return;
						}
						setSaving(true);
						try {
							setVersion(await updateTaskStatus(task.id, version, status));
							message.success('Статус задачи изменён');
							router.refresh();
						} catch (error) {
							message.error(error instanceof Error ? error.message : 'Не удалось изменить статус');
						} finally {
							setSaving(false);
						}
					}}
				/>
			)}
			<TaskDetails task={task} version={version} />
			<div className={styles.grid}>
				<EditTaskForm
					draftKey={
						draftScope
							? `${draftScope}:task:${task.id}:version:${task.version}`
							: undefined
					}
					task={editedTask}
					updateTask={updateTask}
					saveTask={
						canEdit
							? (patch) => saveTask({ ...editedTask, ...patch })
							: undefined
					}
					saving={saving}
				/>
				<div className={styles.right}>
					<Card
						title={'Эталонные значения для планирования'}
						className={styles.card}
					>
						<TaskReferenceMetrics task={editedTask} overdueDays={overdueDays} />
					</Card>
					<Card className={styles.card} title={'Запланированные значения'}>
						<TaskAssigneeMetrics
							task={editedTask}
							assignees={editedTask.assignees}
							overdueDays={overdueDays}
						/>
						<TaskAssignees
							assignees={editedTask.assignees}
							undoRemove={() => undoRemove()}
							showAssigneeAddModal={() => setAdding(true)}
							showAssigneeRemoveModal={setRemoving}
						/>
						{canEdit && (
							<FitEstimate
								taskId={task.id}
								version={version}
								projectId={task.projectId}
								hours={editedTask.hours.planned}
								budget={editedTask.budget.planned}
								assignees={editedTask.assignees}
								disabled={saving}
								onApply={(additions) => {
									updateEditedTask((current) => ({
										...current,
										assignees: [...current.assignees, ...additions]
									}));
									setLastRemoved(null);
								}}
							/>
						)}
					</Card>
					{editedTask.note && <TaskNote note={editedTask.note} />}
				</div>
			</div>
			<TaskActivity
				className={styles['task-activity__card']}
				taskId={task.id}
				onHoursCorrected={(userId, delta) =>
					updateEditedTask((current) => ({
						...current,
						assignees: current.assignees.map((assignee) =>
							assignee.userId === userId
								? { ...assignee, hours: (assignee.hours ?? 0) + delta }
								: assignee
						)
					}))
				}
				version={version}
				assignments={JSON.stringify(
					editedTask.assignees.map(({ userId: user_id, removed }) => ({
						user_id,
						removed
					}))
				)}
			/>
			<DraftAssigneeDialogs
				projectId={task.projectId}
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
