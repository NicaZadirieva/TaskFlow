'use client';

import TaskActivity from '../TaskActivity/TaskActivity';
import { Card, Descriptions, message } from 'antd';

import styles from './index.module.css';

import { useCallback, useMemo, useState } from 'react';

import { Executor } from '@/entities/executor.interface';
import { Task } from '@/entities/task.interface';
import updateTaskRequest from '@/api/requests/task/update_task/client/req';
import { useRouter } from 'next/navigation';
import dayjs from 'dayjs';
import AddAssigneeForm from '../../../assignees/features/AddAssigneeForm';
import AssigneeRemoval from '../../../assignees/features/RemoveAssigneeModal';
import TaskAssigneesWidget from '../../../assignees/widgets/TaskAssigneesWidget';
import { TaskNote } from '../../../shared';
import ShowMetrics from '../../entities/ShowMetrics';
import TaskHeader from '../../entities/TaskHeader';
import EditTaskForm from '../../features/EditTaskForm';
import FitEstimate from '../../features/FitEstimate/FitEstimate';
import { User } from '@/entities/user.interface';

export default function TaskEditor({
	task,
	canEdit,
	users
}: {
	task: Task;
	canEdit: boolean;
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

	/** Последнее удаление — для отката */
	const [lastRemoved, setLastRemoved] = useState<{
		assignee: Executor;
		index: number;
	} | null>(null);

	/* ---------- Обновление задачи из формы ---------- */
	const updateTask = useCallback((patch: Partial<Task>) => {
		updateEditedTask((prev) => ({ ...prev, ...patch }));
	}, []);

	/* ---------- Удаление ---------- */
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

	/* ---------- Добавление ---------- */
	const addAssignee = (assignee: Executor) => {
		// Защита от дубликатов по id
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

	const computeActualBudget = (assignee: Executor) => {
		return assignee.hourly_rate
			? assignee.hourly_rate * (assignee.hours ?? 0)
			: 0;
	};

	const computeEstimatedBudget = (assignee: Executor) => {
		return assignee.hourly_rate
			? assignee.hourly_rate * (assignee.planned ?? 0)
			: 0;
	};

	const computeActualHours = (assignee: Executor) => {
		return assignee.hours ?? 0;
	};

	const computeEstimatedHours = (assignee: Executor) => {
		return assignee.planned ?? 0;
	};

	/* ---------- Просрочка ---------- */
	/**
	 * Вычисление количества дней просрочки.
	 * Просрочка не считается, если:
	 *  - нет даты дедлайна;
	 *  - задача выполнена (статус DONE / CLOSED — подставьте свои значения).
	 * Возвращает целое число дней просрочки (0, если не просрочено).
	 */
	const overdueDays = useMemo(() => {
		if (!editedTask.due_date) {
			return 0;
		}

		// Если задача выполнена — просрочки нет
		const doneStatuses = ['DONE', 'CLOSED', 'COMPLETED'];
		if (doneStatuses.includes(editedTask.status)) {
			return 0;
		}

		const today = dayjs().startOf('day');
		const dueDate = dayjs(editedTask.due_date).startOf('day');

		// Если дедлайн в будущем или сегодня — просрочки нет
		if (!dueDate.isBefore(today)) {
			return 0;
		}

		return today.diff(dueDate, 'day');
	}, [editedTask.due_date, editedTask.status]);

	return (
		<>
			<TaskHeader {...editedTask} />
			<details className={styles.details}>
				<summary>Сведения о задаче</summary>
				<Descriptions
					items={[
						{ key: 'id', label: 'ID задачи', children: task.id },
						{
							key: 'project',
							label: 'ID проекта',
							children: task.project_id ?? 'Без проекта'
						},
						{ key: 'author', label: 'ID автора', children: task.created_by },
						{
							key: 'created',
							label: 'Создана',
							children: task.created_at.toLocaleString('ru-RU')
						},
						{
							key: 'updated',
							label: 'Обновлена',
							children: task.updated_at?.toLocaleString('ru-RU') ?? '—'
						},
						{ key: 'version', label: 'Версия', children: version }
					]}
				/>
			</details>
			<div className={styles.grid}>
				<EditTaskForm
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
						<ShowMetrics
							due_date={editedTask.due_date?.toLocaleDateString('ru-RU')}
							overdueDays={overdueDays /**TODO: посчитать на фронтенде */}
							actualBudget={editedTask.budget.fact ?? 0}
							estimatedBudget={editedTask.budget.planned ?? 0}
							actualHours={editedTask.hours.fact ?? 0}
							estimatedHours={editedTask.hours.planned ?? 0}
						/>
					</Card>
					<Card className={styles.card} title={'Запланированные значения'}>
						<ShowMetrics
							due_date={editedTask.due_date?.toLocaleDateString('ru-RU')}
							overdueDays={overdueDays /**TODO: посчитать на фронтенде */}
							actualBudget={editedTask.assignees.reduce(
								(prev, cur) => prev + computeActualBudget(cur),
								0
							)}
							estimatedBudget={editedTask.assignees.reduce(
								(prev, cur) => prev + computeEstimatedBudget(cur),
								0
							)}
							actualHours={editedTask.assignees.reduce(
								(prev, cur) => prev + computeActualHours(cur),
								0
							)}
							estimatedHours={editedTask.assignees.reduce(
								(prev, cur) => prev + computeEstimatedHours(cur),
								0
							)}
						/>
						<TaskAssigneesWidget
							assignees={editedTask.assignees}
							undoRemove={() => undoRemove()}
							showAssigneeAddModal={() => setAdding(true)}
							showAssigneeRemoveModal={setRemoving}
						/>
						{canEdit && (
							<FitEstimate
								taskId={task.id}
								version={version}
								projectId={task.project_id}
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
							assignee.user_id === userId
								? { ...assignee, hours: (assignee.hours ?? 0) + delta }
								: assignee
						)
					}))
				}
				version={version}
				assignments={JSON.stringify(
					editedTask.assignees.map(({ user_id, removed }) => ({
						user_id,
						removed
					}))
				)}
			/>
			<AddAssigneeForm
				projectId={task.project_id}
				isOpen={adding}
				onClose={() => setAdding(false)}
				save={addAssignee}
				users={users}
			/>

			{removing && (
				<AssigneeRemoval
					assignee={removing}
					onClose={() => setRemoving(null)}
					isOpen={!!removing}
					onRemove={removeAssignee}
				/>
			)}
		</>
	);
}
