'use client';

import { Input, Progress } from 'antd';
import type { PasswordProps } from 'antd/es/input/Password';
import { invitationPasswordStrength } from '@/utils/invitationValidation';
import styles from './index.module.css';

/** Keep Ant Design field bindings while providing accessible password-strength guidance. */
export default function InvitationPassword(props: PasswordProps) {
	const value = typeof props.value === 'string' ? props.value : '';
	const strength = invitationPasswordStrength(value);
	const labels = [
		'Введите пароль',
		'Низкая надёжность',
		'Средняя надёжность',
		'Высокая надёжность'
	];
	return (
		<div>
			<Input.Password
				{...props}
				autoComplete="new-password"
				aria-describedby="invitation-password-hint invitation-password-strength invitation_password_help"
			/>
			<Progress
				percent={(strength * 100) / 3}
				showInfo={false}
				size="small"
				steps={3}
				aria-label="Надёжность пароля"
			/>
			<p
				id="invitation-password-strength"
				className={styles.hint}
				aria-live="polite"
			>
				{labels[strength]}
			</p>
		</div>
	);
}
