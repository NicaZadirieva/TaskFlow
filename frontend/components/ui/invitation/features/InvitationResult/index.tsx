'use client';

import { Button, Card, Result } from 'antd';
import { useEffect, useRef } from 'react';
import styles from './index.module.css';

/** Announce the terminal state and offer sign-in without creating a session. */
export default function InvitationResult({
	success = false
}: {
	success?: boolean;
}) {
	const heading = useRef<HTMLHeadingElement>(null);
	useEffect(() => {
		heading.current?.focus();
	}, []);
	return (
		<Card className={styles.card}>
			<Result
				status={success ? 'success' : 'warning'}
				title={
					<h1 tabIndex={-1} ref={heading}>
						{success
							? 'Готово! Назначение на задачу создано'
							: 'Приглашение недействительно или истекло'}
					</h1>
				}
				subTitle={
					success
						? 'Аккаунт создан. Войдите с email из приглашения и вашим паролем, чтобы приступить к работе.'
						: 'Возможно, ссылка уже использована или заменена новой. Попросите владельца отправить новое приглашение.'
				}
				extra={
					<div className={styles.actions}>
						{!success && (
							<Button href="mailto:">Связаться с приглашающим</Button>
						)}
						<Button type="primary" href="/login">
							Войти в TaskFlow
						</Button>
					</div>
				}
			/>
			{!success && (
				<p className={styles.hint}>
					Ответьте на исходное письмо с приглашением.
				</p>
			)}
		</Card>
	);
}
