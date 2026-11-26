'use client';

import { Tag } from 'antd';
import styles from './index.module.css';

/** Identify the invitation without claiming an unverified expiration date. */
export default function InvitationHeader() {
	return (
		<header className={styles.header}>
			<div className={styles.inner}>
				<div className={styles.logo}>
					<svg viewBox="0 0 32 32" fill="none" aria-hidden="true">
						<rect width="32" height="32" rx="9" fill="currentColor" />
						<path
							d="m9 16 5 5 9-11"
							stroke="white"
							strokeWidth="2.8"
							strokeLinecap="round"
							strokeLinejoin="round"
						/>
					</svg>
					TaskFlow
				</div>
				<Tag>Приглашение на задачу</Tag>
				<span className={styles.expiry}>Ссылка действует 7 дней</span>
			</div>
		</header>
	);
}
