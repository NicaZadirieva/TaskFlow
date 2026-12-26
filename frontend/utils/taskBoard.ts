import type GetCurrentUserResponse from '@/api/dto/user/get_current_user/GetCurrentUserResponse';
import { TenantRole } from '@/api/types/user.types';
import type { Status, Task } from '@/entities/task.interface';

export interface BoardColumn {
	status: Status;
	title: string;
}

/** Columns of the drag & drop board in the order shown on the screen. */
export const BOARD_COLUMNS: BoardColumn[] = [
	{ status: 'OPEN', title: 'OPEN' },
	{ status: 'IN_PROGRESS', title: 'IN PROGRESS' },
	{ status: 'DONE', title: 'DONE' },
	{ status: 'BACKLOG', title: 'BACKLOG' }
];

/** Local per-column task order produced by drag & drop. */
export type ColumnOrder = Partial<Record<Status, number[]>>;

/** Returns the title of a board column for status toasts. */
export function getColumnTitle(status: Status): string {
	const column = BOARD_COLUMNS.find((item) => item.status === status);
	return column ? column.title : status;
}

/**
 * Returns tasks of one column in local drag & drop order.
 * Tasks missing from the local order keep their server order at the end.
 */
export function orderColumnTasks(
	tasks: Task[],
	status: Status,
	order: ColumnOrder
): Task[] {
	const ranks = new Map((order[status] ?? []).map((id, index) => [id, index]));
	return tasks
		.filter((task) => task.status === status)
		.map((task, index) => ({ task, index }))
		.sort((left, right) => {
			const leftRank = ranks.get(left.task.id) ?? Number.POSITIVE_INFINITY;
			const rightRank = ranks.get(right.task.id) ?? Number.POSITIVE_INFINITY;
			if (leftRank === rightRank) {
				return left.index - right.index;
			}
			return leftRank - rightRank;
		})
		.map(({ task }) => task);
}

/**
 * Moves a task into another column position and returns the new column order.
 * `toIndex` is counted among the cards of the target column without the dragged task.
 */
export function moveTaskInOrder(
	tasks: Task[],
	order: ColumnOrder,
	taskId: number,
	toStatus: Status,
	toIndex: number
): ColumnOrder {
	const next: ColumnOrder = {};
	for (const column of BOARD_COLUMNS) {
		const ids = orderColumnTasks(tasks, column.status, order)
			.map((task) => task.id)
			.filter((id) => id !== taskId);
		next[column.status] = ids;
	}
	const target = next[toStatus] ?? [];
	const index = Math.max(0, Math.min(toIndex, target.length));
	target.splice(index, 0, taskId);
	next[toStatus] = target;
	return next;
}

/** Returns the insertion index for a pointer position among card vertical midpoints. */
export function countInsertIndex(
	midpoints: number[],
	pointerY: number
): number {
	return midpoints.filter((middle) => pointerY > middle).length;
}

/** Tells whether the current user may move the task to another status. */
export function canDragTask(
	task: Task,
	currentUser: GetCurrentUserResponse
): boolean {
	if (task.version == null) {
		return false;
	}
	if (currentUser.role === TenantRole.OWNER) {
		return true;
	}
	if (currentUser.role === TenantRole.TEAM) {
		return task.assignees.some(
			(assignee) =>
				assignee.userId === currentUser.user_id &&
				assignee.isActive &&
				!assignee.removed
		);
	}
	return false;
}
