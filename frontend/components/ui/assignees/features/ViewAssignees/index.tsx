'use client';

import { Badge, Descriptions, Space, Tooltip } from 'antd';
import { Executor } from '@/entities/executor.interface';
import styles from './index.module.css';
import { DividerWithMargins } from '@/components/ui/shared';

/** Displays existing task assignments without mutation controls or requests. */
export default function ViewAssignees({
	assignees
}: {
	assignees: Executor[];
}) {
	if (assignees.length === 0) {
		return <>0</>;
	}

	return (
		<Space orientation="vertical" size="middle" className={styles.list}>
			{assignees.map((assignee) => (
				<>
					<Descriptions
						styles={{
							content: {
								fontSize: '12px'
							},
							header: { fontSize: '12px', marginBottom: 0 }
						}}
						key={assignee.id ?? `${assignee.userId}:${assignee.roleInTask}`}
						title={
							<>
								{assignee.userName || assignee.login}{' '}
								{assignee.removed ? (
									<Tooltip title={'Снят с задачи'}>
										<Badge status="error" />
									</Tooltip>
								) : (
									<Tooltip title={'Назначен'}>
										<Badge status="success" />
									</Tooltip>
								)}
							</>
						}

						className={styles.executor}
						column={1}
						size="small"
						items={[
							{ key: 'email', label: 'Email', children: assignee.email },
							{ key: 'role', children: assignee.roleInTask }
						]}
					/>
					<DividerWithMargins />
				</>
			))}
		</Space>
	);
}
