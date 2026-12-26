'use client';

import { useCallback, useEffect, useRef, useState } from 'react';
import type { PointerEvent as ReactPointerEvent, KeyboardEvent as ReactKeyboardEvent } from 'react';
import type { Status, Task } from '@/entities/task.interface';
import { BOARD_COLUMNS, countInsertIndex } from '@/utils/taskBoard';

export interface DragTarget {
	status: Status;
	index: number;
}

export interface DragState {
	taskId: number;
	originStatus: Status;
	originIndex: number;
	width: number;
	height: number;
	offsetX: number;
	offsetY: number;
	clientX: number;
	clientY: number;
	target: DragTarget | null;
	mode: 'pointer' | 'keyboard';
}

export interface DropResult {
	taskId: number;
	fromStatus: Status;
	toStatus: Status;
	toIndex: number;
}

const DRAG_THRESHOLD_PX = 4;

function isInteractivePointerTarget(
	target: EventTarget | null,
	card: HTMLElement
): boolean {
	if (!(target instanceof Element)) {
		return false;
	}
	const interactive = target.closest(
		'a, button, input, select, textarea, [role="button"], [data-drag-ignore]'
	);
	return interactive !== null && interactive !== card;
}

function sameTarget(left: DragTarget | null, right: DragTarget | null): boolean {
	if (left === null || right === null) {
		return left === right;
	}
	return left.status === right.status && left.index === right.index;
}

/**
 * Pointer and keyboard drag & drop state for the task board.
 * Registers column elements, resolves the drop slot under the pointer and
 * reports the final move through `onDrop`; Esc and pointer cancel abort a drag.
 */
export function useTaskBoardDnd(options: {
	canDrag: (task: Task) => boolean;
	onDrop: (result: DropResult) => void;
}) {
	const [drag, setDrag] = useState<DragState | null>(null);
	const dragRef = useRef<DragState | null>(null);
	const columnsRef = useRef(new Map<Status, HTMLElement>());
	const canDragRef = useRef(options.canDrag);
	const onDropRef = useRef(options.onDrop);

	useEffect(() => {
		canDragRef.current = options.canDrag;
		onDropRef.current = options.onDrop;
	});

	const updateDrag = useCallback((next: DragState | null) => {
		dragRef.current = next;
		setDrag(next);
	}, []);

	const setColumnRef = useCallback((status: Status, element: HTMLElement | null) => {
		if (element) {
			columnsRef.current.set(status, element);
			return;
		}
		columnsRef.current.delete(status);
	}, []);

	const findTarget = useCallback(
		(clientX: number, clientY: number, excludedTaskId: number): DragTarget | null => {
			for (const column of BOARD_COLUMNS) {
				const element = columnsRef.current.get(column.status);
				if (!element) {
					continue;
				}
				const rect = element.getBoundingClientRect();
				if (clientX < rect.left || clientX > rect.right) {
					continue;
				}
				const cards = Array.from(
					element.querySelectorAll<HTMLElement>('[data-card-id]')
				).filter((card) => Number(card.dataset.cardId) !== excludedTaskId);
				const midpoints = cards.map((card) => {
					const cardRect = card.getBoundingClientRect();
					return cardRect.top + cardRect.height / 2;
				});
				return { status: column.status, index: countInsertIndex(midpoints, clientY) };
			}
			return null;
		},
		[]
	);

	const countColumnCards = useCallback((status: Status, excludedTaskId: number) => {
		const element = columnsRef.current.get(status);
		if (!element) {
			return 0;
		}
		return Array.from(element.querySelectorAll<HTMLElement>('[data-card-id]')).filter(
			(card) => Number(card.dataset.cardId) !== excludedTaskId
		).length;
	}, []);

	const onCardPointerDown = useCallback(
		(
			event: ReactPointerEvent<HTMLElement>,
			task: Task,
			originIndex: number
		) => {
			if (event.button !== 0 || dragRef.current !== null) {
				return;
			}
			if (!canDragRef.current(task)) {
				return;
			}
			const card = event.currentTarget;
			if (isInteractivePointerTarget(event.target, card)) {
				return;
			}
			const rect = card.getBoundingClientRect();
			const pointerId = event.pointerId;
			const startX = event.clientX;
			const startY = event.clientY;
			const offsetX = startX - rect.left;
			const offsetY = startY - rect.top;
			let started = false;

			const cleanup = () => {
				window.removeEventListener('pointermove', handleMove);
				window.removeEventListener('pointerup', handleUp);
				window.removeEventListener('pointercancel', handleCancel);
				window.removeEventListener('keydown', handleKeyDown);
				document.body.classList.remove('task-board-dragging');
			};
			const cancel = () => {
				cleanup();
				updateDrag(null);
			};
			const handleMove = (moveEvent: PointerEvent) => {
				if (moveEvent.pointerId !== pointerId) {
					return;
				}
				if (!started) {
					const distance = Math.hypot(
						moveEvent.clientX - startX,
						moveEvent.clientY - startY
					);
					if (distance < DRAG_THRESHOLD_PX) {
						return;
					}
					started = true;
					document.body.classList.add('task-board-dragging');
					window.getSelection()?.removeAllRanges();
				}
				const target = findTarget(moveEvent.clientX, moveEvent.clientY, task.id);
				updateDrag({
					taskId: task.id,
					originStatus: task.status,
					originIndex,
					width: rect.width,
					height: rect.height,
					offsetX,
					offsetY,
					clientX: moveEvent.clientX,
					clientY: moveEvent.clientY,
					target,
					mode: 'pointer'
				});
			};
			const handleUp = (upEvent: PointerEvent) => {
				if (upEvent.pointerId !== pointerId) {
					return;
				}
				let result: DropResult | null = null;
				if (started) {
					const target = findTarget(upEvent.clientX, upEvent.clientY, task.id);
					const current = dragRef.current;
					if (
						target &&
						current &&
						!(target.status === current.originStatus && target.index === current.originIndex)
					) {
						result = {
							taskId: task.id,
							fromStatus: current.originStatus,
							toStatus: target.status,
							toIndex: target.index
						};
					}
				}
				cleanup();
				updateDrag(null);
				if (started) {
					// The browser fires a click after pointerup; it must not open the task.
					const suppressClick = (clickEvent: MouseEvent) => {
						clickEvent.stopPropagation();
						clickEvent.preventDefault();
						window.removeEventListener('click', suppressClick, true);
					};
					window.addEventListener('click', suppressClick, true);
					window.setTimeout(() => {
						window.removeEventListener('click', suppressClick, true);
					}, 50);
				}
				if (result) {
					onDropRef.current(result);
				}
			};
			const handleCancel = () => cancel();
			const handleKeyDown = (keyEvent: KeyboardEvent) => {
				if (keyEvent.key === 'Escape') {
					keyEvent.preventDefault();
					cancel();
				}
			};

			window.addEventListener('pointermove', handleMove);
			window.addEventListener('pointerup', handleUp);
			window.addEventListener('pointercancel', handleCancel);
			window.addEventListener('keydown', handleKeyDown);
		},
		[findTarget, updateDrag]
	);

	const onCardKeyDown = useCallback(
		(
			event: ReactKeyboardEvent<HTMLElement>,
			task: Task,
			originIndex: number
		) => {
			if (event.key !== ' ') {
				return;
			}
			if (dragRef.current !== null || !canDragRef.current(task)) {
				return;
			}
			event.preventDefault();
			const card = event.currentTarget;
			const rect = card.getBoundingClientRect();
			updateDrag({
				taskId: task.id,
				originStatus: task.status,
				originIndex,
				width: rect.width,
				height: rect.height,
				offsetX: rect.width / 2,
				offsetY: rect.height / 2,
				clientX: rect.left + rect.width / 2,
				clientY: rect.top + rect.height / 2,
				target: { status: task.status, index: originIndex },
				mode: 'keyboard'
			});

			const clampIndex = (status: Status, index: number) => {
				const count = countColumnCards(status, task.id);
				return Math.max(0, Math.min(index, count));
			};
			const shiftColumn = (target: DragTarget, direction: number): DragTarget => {
				const columnIndex = BOARD_COLUMNS.findIndex(
					(column) => column.status === target.status
				);
				const nextColumn = BOARD_COLUMNS[columnIndex + direction];
				if (!nextColumn) {
					return target;
				}
				return {
					status: nextColumn.status,
					index: clampIndex(nextColumn.status, target.index)
				};
			};

			const finish = (commit: boolean) => {
				window.removeEventListener('keydown', handleKeyDown);
				const current = dragRef.current;
				updateDrag(null);
				if (!commit || !current || !current.target) {
					return;
				}
				const unchanged =
					current.target.status === current.originStatus &&
					current.target.index === current.originIndex;
				if (unchanged) {
					return;
				}
				onDropRef.current({
					taskId: task.id,
					fromStatus: current.originStatus,
					toStatus: current.target.status,
					toIndex: current.target.index
				});
			};
			const handleKeyDown = (keyEvent: KeyboardEvent) => {
				const current = dragRef.current;
				if (!current || current.taskId !== task.id) {
					return;
				}
				if (keyEvent.key === 'Escape') {
					keyEvent.preventDefault();
					finish(false);
					return;
				}
				if (keyEvent.key === ' ' || keyEvent.key === 'Enter') {
					keyEvent.preventDefault();
					finish(true);
					return;
				}
				if (keyEvent.key === 'ArrowLeft' || keyEvent.key === 'ArrowRight') {
					keyEvent.preventDefault();
					if (!current.target) {
						return;
					}
					const direction = keyEvent.key === 'ArrowLeft' ? -1 : 1;
					const target = shiftColumn(current.target, direction);
					if (!sameTarget(target, current.target)) {
						updateDrag({ ...current, target });
					}
					return;
				}
				if (keyEvent.key === 'ArrowUp' || keyEvent.key === 'ArrowDown') {
					keyEvent.preventDefault();
					if (!current.target) {
						return;
					}
					const direction = keyEvent.key === 'ArrowUp' ? -1 : 1;
					const nextIndex = clampIndex(
						current.target.status,
						current.target.index + direction
					);
					if (nextIndex !== current.target.index) {
						updateDrag({
							...current,
							target: { ...current.target, index: nextIndex }
						});
					}
				}
			};
			window.addEventListener('keydown', handleKeyDown);
		},
		[countColumnCards, updateDrag]
	);

	return { drag, setColumnRef, onCardPointerDown, onCardKeyDown };
}
