'use client';

import { Badge, Descriptions, Space, Tooltip } from 'antd';
import { Executor } from '@/entities/executor.interface';
import styles from './index.module.css';
import { DividerWithMargins } from '@/components/ui/shared';

/** Displays existing task assignments without mutation controls or requests. */
export default function ViewAssignees({ assignees }: { assignees: Executor[] }) {
	if (assignees.length === 0) {
		return <>0</>;
	}

	return (
		<Space orientation="vertical" size="middle" className={styles.list}>
			{assignees.map((assignee) => (
				<>
					<Descriptions
						styles={{'content': {
							fontSize: '12px'
						}, 'header': {fontSize: '12px', marginBottom: 0}}}
						key={assignee.id ?? assignee.user_id}
						title={<>{assignee.user_name} {assignee.removed ? <Tooltip title={'Снят с задачи'}><Badge status='error'/></Tooltip> : <Tooltip title={'Назначен'}><Badge status='success'/></Tooltip>
						}</>}

						className={styles.executor}
						column={1}
						size="small"
						items={[
							{ key: 'role', children: assignee.role_in_task },
						
							...(assignee.removed && assignee.remove_reason
								? [
									{
										key: 'reason',
										label: 'Причина снятия',
										children: assignee.remove_reason
									}
								]
								: [])
						]}
					/>
					<DividerWithMargins/>
				</>
			))}
		</Space>
	);
}
