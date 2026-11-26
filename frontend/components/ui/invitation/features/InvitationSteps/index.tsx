'use client';

import { Steps } from 'antd';
import styles from './index.module.css';

/** Describe registration and the separate sign-in required by the acceptance API. */
export default function InvitationSteps() {
	return (
		<section className={styles.section} aria-labelledby="invitation-steps">
			<h2 id="invitation-steps">Что будет после регистрации</h2>
			<Steps
				size="small"
				current={-1}
				responsive
				items={[
					{ title: 'Создайте аккаунт', description: 'Укажите имя и пароль' },
					{
						title: 'Получите назначение',
						description: 'Роль TEAM и задача в команде'
					},
					{ title: 'Приступайте', description: 'Войдите в свой аккаунт' }
				]}
			/>
		</section>
	);
}
