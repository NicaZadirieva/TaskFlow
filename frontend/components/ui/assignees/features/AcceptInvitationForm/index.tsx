'use client';

import { Button, Form, Input, Alert } from 'antd';
import Link from 'next/link';
import { useState } from 'react';
import acceptInvitation from '@/api/requests/invitation/accept/client/req';

/** Register only the email and team role encoded by the invitation. */
export default function AcceptInvitationForm({ token }: { token: string }) {
	const [pending, setPending] = useState(false);
	const [done, setDone] = useState(false);
	const [error, setError] = useState('');
	const submit = async (values: { name: string; password: string }) => {
		setPending(true);
		setError('');
		try {
			await acceptInvitation({ token, ...values });
			setDone(true);
		} catch (error) {
			setError(error instanceof Error ? error.message : 'Ошибка регистрации');
		} finally {
			setPending(false);
		}
	};
	if (done) {
		return (
			<p>
				Вы зарегистрированы и назначены исполнителем.{' '}
				<Link href="/login">Войти в TaskFlow</Link>
			</p>
		);
	}
	return (
		<Form layout="vertical" onFinish={submit}>
			{error && <Alert title={error} type="error" />}
			<Form.Item
				name="name"
				label="Имя"
				rules={[{ required: true, whitespace: true }, { max: 100 }]}
			>
				<Input autoComplete="name" maxLength={100} />
			</Form.Item>
			<Form.Item
				name="password"
				label="Пароль"
				rules={[
					{ required: true },
					{ min: 8, message: 'Минимум 8 символов' },
					{ max: 72 }
				]}
			>
				<Input.Password autoComplete="new-password" maxLength={72} />
			</Form.Item>
			<Button
				htmlType="submit"
				type="primary"
				loading={pending}
				disabled={!token}
			>
				Зарегистрироваться и принять приглашение
			</Button>
		</Form>
	);
}
