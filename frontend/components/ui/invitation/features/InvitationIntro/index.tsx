'use client';

import { Avatar, Card } from 'antd';
import styles from './index.module.css';

/** Explain the invitation without inventing task or recipient data absent from the API. */
export default function InvitationIntro() {
	return (
		<section className={styles.intro} aria-labelledby="invitation-title">
			<p className={styles.eyebrow}>Новый участник · новая задача</p>
			<h1 id="invitation-title">Хорошая работа начинается с приглашения</h1>
			<p className={styles.lead}>
				Вас приглашают в TaskFlow. Создайте аккаунт, чтобы присоединиться к
				команде и приступить к задаче.
			</p>
			<Card className={styles.card}>
				<div className={styles.content}>
					<Avatar
						size={40}
						shape="square"
						className={styles.icon}
						aria-hidden="true"
					>
						↗
					</Avatar>
					<div>
						<h2>Ваша задача уже ждёт вас</h2>
						<p>
							После регистрации вы станете участником команды и получите
							назначение. Детали задачи будут доступны после входа.
						</p>
						<p className={styles.recipient}>
							Аккаунт будет создан для email, на который отправлено приглашение.
						</p>
					</div>
				</div>
			</Card>
		</section>
	);
}
