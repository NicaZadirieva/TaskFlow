'use client';
// TODO: временно поставила use client. Нужно понять почему ошибка
import cn from 'classnames';
import { Button, Space, Tooltip } from 'antd';

import { Executor } from '@/entities/executor.interface';
import { DeleteOutlined, UndoOutlined } from '@ant-design/icons';
import styles from './index.module.css';
import AssignmentWorkSchedule from '../AssignmentWorkSchedule';

export default function TaskAssignee({
	assignee,
	onChoose,
	onUndo,
	canEdit = true
}: {
	assignee: Executor;
	canEdit?: boolean;
	onChoose: (assignee: Executor) => void;
	onUndo: (assignee: Executor) => void;
}) {
	const overdue = (assignee.hours ?? 0) > (assignee.planned ?? 0);
	const removed = !!assignee.removed;
	const schedule = assignee.effective_work_schedule;

	return (
		<div
			key={assignee.id}
			className={cn(styles['assignee-row'], styles.row, {
				[styles['assignee-row--removed']]: removed
			})}
		>
			<div className={styles.details}>
				<div className={cn(styles.name, { [styles.struckThrough]: removed })}>
					{assignee.userName || assignee.login}
					{removed && <span className={styles.removedBadge}>removed</span>}
				</div>
				<div className={styles.role}>
					{removed && assignee.removeReason ? (
						<span className={styles.removalReason}>
							причина: {assignee.removeReason}
						</span>
					) : (
						assignee.roleInTask
					)}
				</div>
				{schedule && (
					<div className={styles.role}>
						{schedule.strategy === 'daily_norm'
							? `Норма: ${schedule.daily_hours} ч/день`
							: `Местный интервал: ${schedule.start.slice(0, 5)}–${schedule.end.slice(0, 5)}`}
					</div>
				)}
				{canEdit && !removed && assignee.taskId && (
					<AssignmentWorkSchedule
						assignee={assignee}
						taskId={assignee.taskId}
					/>
				)}
			</div>

			<span
				className={cn(styles.hours, {
					[styles.overdue]: overdue && !removed,
					[styles.struckThrough]: removed
				})}
			>
				<b
					className={cn(styles.actualHours, {
						[styles.overdue]: overdue && !removed
					})}
				>
					{assignee.hours}
				</b>{' '}
				/ {assignee.planned} ч
			</span>

			{canEdit && (
				<Space
					size={2}
					className={cn(styles['assignee-actions'], styles.actions)}
				>
					{removed ? (
						<Tooltip title="Восстановить">
							<Button
								type="text"
								size="small"
								icon={<UndoOutlined />}
								onClick={() => onUndo(assignee)}
							/>
						</Tooltip>
					) : (
						<Tooltip title="Удалить">
							<Button
								type="text"
								size="small"
								danger
								icon={<DeleteOutlined />}
								onClick={() => onChoose(assignee)}
							/>
						</Tooltip>
					)}
				</Space>
			)}
		</div>
	);
}
