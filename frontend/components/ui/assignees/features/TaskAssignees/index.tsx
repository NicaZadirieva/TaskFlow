'use client';
import cn from 'classnames';

import styles from './index.module.css';
import { Executor } from '@/entities/executor.interface';
import { PlusOutlined } from '@ant-design/icons';
import { Button, Space, Typography } from 'antd';
import { useMemo } from 'react';
import TaskAssignee from '../TaskAssignee';

const { Text } = Typography;

export default function TaskAssignees({
	assignees,
	undoRemove,
	showAssigneeAddModal,
	showAssigneeRemoveModal,
	canEdit = true
}: {
	assignees: Executor[];
	undoRemove: (assignee: Executor) => void;
	showAssigneeAddModal: () => void;
	showAssigneeRemoveModal: (assignee: Executor) => void;
	canEdit?: boolean;
}) {
	const activeCount = useMemo(
		() => assignees.filter((a) => !a.removed).length,
		[assignees]
	);
	const removedCount = assignees.length - activeCount;

	return (
		<>
			<div className={styles.heading}>
				<Text type="secondary" className={styles.title}>
					Исполнители
				</Text>
				<Space size={6} align="center">
					<Text strong className={styles.activeCount}>
						{activeCount}
					</Text>
					<Text
						className={cn(styles.removedCount, {
							[styles.hidden]: removedCount === 0
						})}
					>
						−{removedCount || 0}
					</Text>
					{canEdit && <Button
						type="link"
						size="small"
						onClick={showAssigneeAddModal}
						className={styles.addButton}
					>
						<PlusOutlined className={styles.addIcon} />
						добавить
					</Button>}
				</Space>
			</div>
			<div className={styles.scrollArea}>
				<Space orientation="vertical" size={4} className={styles.assigneeList}>
					{assignees.map((assignee) => {
						return (
							<TaskAssignee
								key={assignee.id ?? `${assignee.userId}:${assignee.roleInTask}`}
								assignee={assignee}
								canEdit={canEdit}
								onChoose={showAssigneeRemoveModal}
								onUndo={(assignee) => undoRemove(assignee)}
							/>
						);
					})}
				</Space>
			</div>
		</>
	);
}
