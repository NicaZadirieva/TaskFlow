'use client';

import { useCallback, useRef, useState } from 'react';
import { DragDropContext, Draggable, Droppable } from '@hello-pangea/dnd';
import type { DropResult } from '@hello-pangea/dnd';
import { useRouter } from 'next/navigation';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { Empty, message } from 'antd';
import cn from 'classnames';
import styles from './index.module.css';
import getTasksClientReq from '@/api/requests/task/get_tasks/client/req';
import updateTaskStatus from '@/api/requests/task/update_status/client/req';
import { Task, Status } from '@/entities/task.interface';
import type { User } from '@/entities/user.interface';
import GetCurrentUserResponse from '@/api/dto/user/get_current_user/GetCurrentUserResponse';
import { fromTaskOut } from '@/api/dto/task/get_tasks/mapper/fromTaskOut';
import { TenantRole } from '@/api/types/user.types';
import { visibleTasks } from '@/utils/visibleTasks';
import {
	BOARD_COLUMNS,
	ColumnOrder,
	canDragTask,
	getColumnTitle,
	moveTaskInOrder,
	orderColumnTasks
} from '@/utils/taskBoard';
import ClientTaskNotice from '../../../shared/ClientTaskNotice';
import { DividerWithMargins } from '@/components/ui/shared';
import TaskExport from '../../features/TaskExport';
import TaskDragCard from '../../features/TaskDragCard';
import TaskDragToast from '../../features/TaskDragToast';
import TimeCostsEditor from '../../../assignees/features/UpdateTimeCostModal';

interface MoveToast {
	messageId: number;
	message: string;
	taskId: number;
	prevStatus: Status;
	prevOrder: ColumnOrder;
}

/**
 * Task board with drag & drop columns by status: cards move with pointer or keyboard,
 * status changes are saved to the backend and can be undone from the toast.
 */
export default function TasksInDragDrop({
	currentUser,
	initialTasks,
	search
}: {
	currentUser: GetCurrentUserResponse;
	initialTasks: Task[];
	initialUsers: User[];
	search: string;
}) {
	const router = useRouter();
	const queryClient = useQueryClient();
	const toastSeq = useRef(0);
	const [pending, setPending] = useState(false);
	const [order, setOrder] = useState<ColumnOrder>({});
	const [toast, setToast] = useState<MoveToast | null>(null);
	const [timeTaskId, setTimeTaskId] = useState<number | null>(null);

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

	const visible = visibleTasks(tasks, currentUser.role);
	const timeTask = visible.find((task) => task.id === timeTaskId) ?? null;

	const updateCachedStatus = useCallback(
		(taskId: number, status: Status, version?: number) => {
			queryClient.setQueriesData<Task[]>({ queryKey: ['tasks'] }, (list) =>
				list?.map((item) => {
					if (item.id !== taskId) {
						return item;
					}
					if (version == null) {
						return { ...item, status };
					}
					return { ...item, status, version };
				})
			);
		},
		[queryClient]
	);

	const handleDrop = (result: DropResult) => {
		if (
			!result.destination ||
			(result.source.droppableId === result.destination.droppableId &&
				result.source.index === result.destination.index)
		) {
			return;
		}
		const move = {
			taskId: Number(result.draggableId),
			fromStatus: result.source.droppableId as Status,
			toStatus: result.destination.droppableId as Status,
			toIndex: result.destination.index
		};
		const task = visible.find((item) => item.id === move.taskId);
		if (!task) {
			return;
		}
		const prevOrder = order;
		setOrder(
			moveTaskInOrder(tasks, order, move.taskId, move.toStatus, move.toIndex)
		);
		if (move.fromStatus === move.toStatus) {
			return;
		}
		updateCachedStatus(task.id, move.toStatus);
		if (task.version == null) {
			return;
		}
		setPending(true);
		setToast(null);
		updateTaskStatus(task.id, task.version, move.toStatus)
			.then((version) => {
				toastSeq.current += 1;
				setToast({
					messageId: toastSeq.current,
					message: `Задача перемещена в ${getColumnTitle(move.toStatus)}`,
					taskId: task.id,
					prevStatus: move.fromStatus,
					prevOrder
				});
				updateCachedStatus(task.id, move.toStatus, version);
				void queryClient.invalidateQueries({ queryKey: ['deadline-warnings'] });
				void queryClient.invalidateQueries({ queryKey: ['tasks'] });
			})
			.catch((error: Error) => {
				updateCachedStatus(task.id, move.fromStatus);
				setOrder(prevOrder);
				setToast(null);
				message.error(error.message || 'Не удалось изменить статус');
			})
			.finally(() => setPending(false));
	};

	const canDrag = useCallback(
		(task: Task) => !pending && canDragTask(task, currentUser),
		[currentUser, pending]
	);
	const dismissToast = useCallback(() => setToast(null), []);

	const handleUndo = useCallback(() => {
		if (!toast) {
			return;
		}
		const current = tasks.find((task) => task.id === toast.taskId);
		const restore = toast;
		setToast(null);
		setOrder(restore.prevOrder);
		if (!current) {
			return;
		}
		const movedStatus = current.status;
		const movedVersion = current.version;
		updateCachedStatus(restore.taskId, restore.prevStatus);
		if (movedVersion == null) {
			return;
		}
		setPending(true);
		updateTaskStatus(restore.taskId, movedVersion, restore.prevStatus)
			.then((version) => {
				updateCachedStatus(restore.taskId, restore.prevStatus, version);
				void queryClient.invalidateQueries({ queryKey: ['deadline-warnings'] });
				void queryClient.invalidateQueries({ queryKey: ['tasks'] });
			})
			.catch((error: Error) => {
				updateCachedStatus(restore.taskId, movedStatus, movedVersion);
				setOrder({});
				void queryClient.invalidateQueries({ queryKey: ['tasks'] });
				message.error(error.message || 'Не удалось отменить перенос');
			})
			.finally(() => setPending(false));
	}, [toast, tasks, updateCachedStatus, queryClient]);

	const activeAssignees = timeTask
		? timeTask.assignees.filter(
			(assignee) =>
				assignee.userId === currentUser.user_id &&
					!assignee.removed &&
					assignee.isActive
		)
		: [];
	const activeAssignee = activeAssignees[0] ?? null;

	const hasTasks = visible.length > 0;
	const noticeVisible = currentUser.role === TenantRole.CLIENT;

	return (
		<>
			<TaskExport tasks={visible} search={search} />
			<DividerWithMargins />
			{noticeVisible && <ClientTaskNotice />}
			{!hasTasks && (
				<Empty description="Задачи не найдены. Попробуйте изменить фильтры." />
			)}
			<DragDropContext onDragEnd={handleDrop}>
				{/**display flex здесь, так как библиотека hello-pangea/dnd заменяет на display: block */}
				<div className={styles.board} data-name="Board" style={{display: 'flex'}}>
					{BOARD_COLUMNS.map((column) => {
						const columnTasks = orderColumnTasks(visible, column.status, order);
						return (
							<Droppable key={column.status} droppableId={column.status}>
								{(provided, snapshot) => (
									<section
										ref={provided.innerRef}
										{...provided.droppableProps}
										data-name={`Column · ${column.title}`}
										className={cn(styles.column, {
											[styles.columnTarget]: snapshot.isDraggingOver
										})}
										aria-label={`Колонка ${column.title}`}
									>
										<header
											className={styles.columnHead}
											data-name="Column head"
										>
											<span className={styles.dot} aria-hidden="true" />
											<span className={styles.columnTitle}>{column.title}</span>
											<span className={styles.count}>{columnTasks.length}</span>
											<span className={styles.headSpacer} />
										</header>
										<div className={styles.columnBody}>
											{columnTasks.map((task, index) => (
												<Draggable
													key={task.id}
													draggableId={String(task.id)}
													index={index}
													isDragDisabled={!canDrag(task)}
												>
													{(card, state) => (
														<div
															ref={card.innerRef}
															{...card.draggableProps}
															{...card.dragHandleProps}
														>
															<TaskDragCard
																task={task}
																canManageAssignees={currentUser.role === TenantRole.OWNER}
																draggable={canDrag(task)}
																dragging={state.isDragging}
																onOpen={(item) =>
																	router.push(`/task/${item.id}`)
																}
																onChangeHours={(item) => setTimeTaskId(item.id)}
															/>
														</div>
													)}
												</Draggable>
											))}
											{provided.placeholder}
										</div>
									</section>
								)}
							</Droppable>
						);
					})}
				</div>
			</DragDropContext>
			{toast && (
				<TaskDragToast
					message={toast.message}
					messageId={toast.messageId}
					onUndo={handleUndo}
					onDismiss={dismissToast}
				/>
			)}
			<TimeCostsEditor
				open={timeTask !== null}
				taskId={timeTask?.id ?? 0}
				assignee={activeAssignee}
				assignees={activeAssignees}
				taskTitle={timeTask?.title}
				onClose={() => setTimeTaskId(null)}
			/>
		</>
	);
}
