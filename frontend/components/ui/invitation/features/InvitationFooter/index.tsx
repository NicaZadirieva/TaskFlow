'use client';

import { Collapse } from 'antd';
import styles from './index.module.css';

/** Explain the email origin and clearly identify legal placeholders. */
export default function InvitationFooter() {
	return (
		<footer className={styles.footer}>
			<div className={styles.inner}>
				<p>© TaskFlow · Совместная работа без лишнего шума</p>
				<Collapse
					ghost
					size="small"
					items={[
						{
							key: 'origin',
							label: 'Почему я получил это приглашение?',
							children:
								'Владелец организации указал ваш email при приглашении на задачу. Если вы не ожидали письмо, уточните детали у отправителя, ответив на исходное письмо.'
						}
					]}
				/>
			</div>
		</footer>
	);
}
