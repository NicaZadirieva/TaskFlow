import cn from 'classnames';
import knowledgeStyles from '../../knowledge.module.css';
import type { ReactNode } from 'react';
import { Card, Divider, Typography } from 'antd';
import styles from '@/components/ui/task/features/EditTaskForm/index.module.css';

/** Keep knowledge forms visually consistent with the task creation form. */
export default function KnowledgeFormShell({ title, children }: { title: string; children: ReactNode }) {
	return <Card className={cn(styles.card, knowledgeStyles.formCard)} variant="borderless" classNames={{ body: styles.cardBody }}>
		<div className={styles.header}><Typography.Title level={4} className={styles.title}>{title}</Typography.Title></div>
		<Divider className={styles.divider} />
		{children}
	</Card>;
}
