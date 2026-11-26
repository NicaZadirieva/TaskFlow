'use client';

import { Card, Skeleton } from 'antd';
import styles from './index.module.css';

/** Announce route loading and reserve space for invitation content and registration. */
export default function InvitationLoading() {
	return (
		<div
			className={styles.loading}
			role="status"
			aria-label="Загрузка приглашения"
			aria-busy="true"
		>
			<Skeleton active title paragraph={{ rows: 2 }} />
			<Card>
				<Skeleton active paragraph={{ rows: 3 }} />
			</Card>
			<Card>
				<Skeleton active paragraph={{ rows: 7 }} />
			</Card>
		</div>
	);
}
