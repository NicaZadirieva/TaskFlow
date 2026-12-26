'use client';

import type { KeyboardEvent, MouseEvent, PointerEvent } from 'react';
import { useState } from 'react';
import cn from 'classnames';
import {
	CheckCircleFilled,
	ClockCircleOutlined,
	DeleteOutlined,
	UndoOutlined,
	HolderOutlined
} from '@ant-design/icons';
import { Button, Tooltip } from 'antd';
import type { Priority, Task } from '@/entities/task.interface';
import type { Executor } from '@/entities/executor.interface';
import { useRemoveAssignee } from '@/hooks/useRemoveAssignee';
import { useReassignAssignee } from '@/hooks/useReassignAssignee';
import RemoveAssigneeModal from '../../../assignees/features/RemoveAssigneeModal';
import styles from './index.module.css';

const PRIORITY_LABELS: Record<Priority, string> = {
	low: 'Низкий',
	medium: 'Средний',
	high: 'Высокий',
	critical: 'Критический'
};

const PRIORITY_TONES: Record<Priority, string> = {
	low: styles.toneCyan,
	medium: styles.toneWarning,
	high: styles.toneDanger,
	critical: styles.tonePurple
};

function formatNumber(value: number): string {
	return value.toLocaleString('ru-RU', { maximumFractionDigits: 2 });
}

function getBarWidth(fact: number, planned: number): number {
	if (planned <= 0) {
		return fact > 0 ? 100 : 0;
	}
	return Math.min(100, Math.round((fact / planned) * 100));
}

function isInnerInteractiveTarget(event: MouseEvent<HTMLElement>): boolean {
	const target = event.target;
	if (!(target instanceof Element)) {
		return false;
	}
	const interactive = target.closest('a, button, input, select, textarea');
	return interactive !== null && interactive !== event.currentTarget;
}

/**
 * Compact task card for the drag & drop board.
 * Shows priority, code, title, tags, hours/budget progress, assignee and a time editor trigger.
 */
export default function TaskDragCard({
	task,
	dragging = false,
	draggable = true,
	canManageAssignees = false,
	onOpen,
	onChangeHours,
	onPointerDown,
	onKeyDown
}: {
	task: Task;
	dragging?: boolean;
	draggable?: boolean;
	canManageAssignees?: boolean;
	onOpen?: (task: Task) => void;
	onChangeHours?: (task: Task) => void;
	onPointerDown?: (event: PointerEvent<HTMLElement>) => void;
	onKeyDown?: (event: KeyboardEvent<HTMLElement>) => void;
}) {
	const [removing, setRemoving] = useState<Executor | null>(null);
	const removeAssignee = useRemoveAssignee({ taskId: task.id });
	const reassignAssignee = useReassignAssignee({ taskId: task.id });
	const actualHours = task.executorsHours.fact ?? task.hours.fact ?? 0;
	const plannedHours = task.executorsHours.planned ?? task.hours.planned ?? 0;
	const actualBudget = task.executorsBudget.fact ?? task.budget.fact ?? 0;
	const plannedBudget =
		task.executorsBudget.planned ?? task.budget.planned ?? 0;
	const hoursOver = actualHours > plannedHours;
	const budgetOver = actualBudget > plannedBudget;
	const tags = task.tags ?? [];
	const visibleTags = tags.slice(0, 2);
	const hiddenTagsCount = tags.length - visibleTags.length;

	const handleClick = (event: MouseEvent<HTMLElement>) => {
		if (isInnerInteractiveTarget(event)) {
			return;
		}
		onOpen?.(task);
	};
	const handleKeyDown = (event: KeyboardEvent<HTMLElement>) => {
		if (event.key === ' ') {
			onKeyDown?.(event);
			return;
		}
		if (event.key === 'Enter' && event.target === event.currentTarget) {
			event.preventDefault();
			onOpen?.(task);
		}
	};

	return (
		<>
			<article
				data-card-id={task.id}
				data-name={`Card · TF-${task.id}`}
				className={cn(styles.card, {
					[styles.dragging]: dragging,
					[styles.draggable]: draggable
				})}
				tabIndex={0}
				aria-label={`Задача TF-${task.id}: ${task.title}`}
				aria-roledescription={
					draggable ? 'перетаскиваемая карточка' : undefined
				}
				onClick={handleClick}
				onKeyDown={handleKeyDown}
				onPointerDown={onPointerDown}
			>
				<div className={styles.top} data-name="Card top">
					<span
						data-name="Tag · priority"
						className={cn(styles.priority, PRIORITY_TONES[task.priority])}
					>
						{PRIORITY_LABELS[task.priority]}
					</span>
					{task.status === 'DONE' && (
						<span className={styles.done}>
							<CheckCircleFilled className={styles.doneIcon} />
							Готово
						</span>
					)}
					<span className={styles.spacer} />
					<span className={styles.code}>TF-{task.id}</span>
					<HolderOutlined className={styles.grip} aria-hidden="true" />
				</div>
				<h3 className={styles.title}>{task.title}</h3>
				{visibleTags.length > 0 && (
					<div className={styles.tags} data-name="Tags">
						{visibleTags.map((tag) => (
							<span key={tag.name} className={styles.tag} data-name="Tag">
								{tag.name}
							</span>
						))}
						{hiddenTagsCount > 0 && (
							<span className={styles.tag}>+{hiddenTagsCount}</span>
						)}
					</div>
				)}
				<div className={styles.progress} data-name="Progress">
					<div className={styles.metric} data-name="Metric · Время">
						<div className={styles.metricHead}>
							<span className={styles.metricLabel}>Время</span>
							<span
								className={cn(styles.metricValue, {
									[styles.overValue]: hoursOver,
									[styles.okValue]: !hoursOver
								})}
							>
								{formatNumber(actualHours)} / {formatNumber(plannedHours)} ч
							</span>
						</div>
						<div className={styles.track} data-name="Track">
							<div
								className={cn(styles.fill, {
									[styles.overFill]: hoursOver,
									[styles.okFill]: !hoursOver
								})}
								style={{ width: `${getBarWidth(actualHours, plannedHours)}%` }}
							/>
						</div>
					</div>
					<div className={styles.metric} data-name="Metric · Бюджет">
						<div className={styles.metricHead}>
							<span className={styles.metricLabel}>Бюджет</span>
							<span
								className={cn(styles.metricValue, {
									[styles.overValue]: budgetOver,
									[styles.okValue]: !budgetOver
								})}
							>
								{formatNumber(actualBudget)} / {formatNumber(plannedBudget)} ₽
							</span>
						</div>
						<div className={styles.track} data-name="Track">
							<div
								className={cn(styles.fill, {
									[styles.overFill]: budgetOver,
									[styles.okFill]: !budgetOver
								})}
								style={{
									width: `${getBarWidth(actualBudget, plannedBudget)}%`
								}}
							/>
						</div>
					</div>
				</div>
				{task.assignees.map((assignee) => (
					<div
						key={assignee.id ?? `${assignee.userId}:${assignee.roleInTask}`}
						className={styles.assignee}
						data-name="Assignee"
					>
						<span className={styles.assigneeInfo}>
							<span
								className={cn(styles.assigneeName, {
									[styles.removed]: assignee.removed
								})}
							>
								{assignee.userName || assignee.login}
							</span>
							{assignee.removed ? (
								<Tooltip trigger={['hover', 'focus']} title={assignee.removeReason || 'Причина не указана'}>
									<span className={styles.assigneeRole} tabIndex={0}>
										Снят с задачи
									</span>
								</Tooltip>
							) : (
								<span className={styles.assigneeRole}>{assignee.roleInTask}</span>
							)}
						</span>
						<span className={styles.assigneeHours}>
							<span className={styles.assigneeValue}>
								{formatNumber(assignee.hours ?? 0)} /{' '}
								{formatNumber(assignee.planned ?? 0)} ч
							</span>
							<span className={styles.assigneeHint}>факт / план</span>
						</span>
						{canManageAssignees && (
							<Tooltip
								title={
									assignee.removed ? 'Повторно назначить' : 'Снять с задачи'
								}
							>
								<Button
									type="text"
									size="small"
									className={styles.assigneeAction}
									aria-label={`${assignee.removed ? 'Повторно назначить' : 'Снять с задачи'}: ${assignee.userName || assignee.login}`}
									icon={
										assignee.removed ? <UndoOutlined /> : <DeleteOutlined />
									}
									disabled={
										removeAssignee.isPending || reassignAssignee.isPending
									}
									onClick={() =>
										assignee.removed
											? reassignAssignee.mutate(assignee)
											: setRemoving(assignee)
									}
								/>
							</Tooltip>
						)}
					</div>
				))}
				<button
					type="button"
					data-name="Change hours"
					className={styles.changeHours}
					onClick={() => onChangeHours?.(task)}
				>
					<ClockCircleOutlined className={styles.clockIcon} />
					Изменить свои часы
				</button>
			</article>
			{canManageAssignees && removing && (
				<RemoveAssigneeModal
					isOpen
					assignee={removing}
					onClose={() => setRemoving(null)}
					onRemove={async (assignee) => {
						await removeAssignee.mutateAsync(assignee);
						setRemoving(null);
					}}
				/>
			)}
		</>
	);
}
