'use client';

import { Button, Form, Input, Alert, Card, Checkbox } from 'antd';
import { useRef, useState, type ReactNode } from 'react';
import acceptInvitation from '@/api/requests/invitation/accept/client/req';
import InvitationAcceptanceError from '@/api/requests/invitation/accept/error';
import InvitationResult from '@/components/ui/invitation/features/InvitationResult';
import InvitationPassword from '@/components/ui/invitation/features/InvitationPassword';
import InvitationLegal from '@/components/ui/invitation/features/InvitationLegal';
import {
	isInvitationNameValid,
	isInvitationPasswordValid
} from '@/utils/invitationValidation';
import styles from './index.module.css';

interface RegistrationValues {
	name: string;
	password: string;
	confirmation: string;
	consent: boolean;
}

/** Register only the email and team role encoded by the invitation. */
export default function AcceptInvitationForm({
	token,
	children
}: {
	token: string;
	children?: ReactNode;
}) {
	const [form] = Form.useForm<RegistrationValues>();
	const values = Form.useWatch([], form) as
		Partial<RegistrationValues> | undefined;
	const [pending, setPending] = useState(false);
	const [done, setDone] = useState(false);
	const [invalid, setInvalid] = useState(false);
	const [error, setError] = useState('');
	const [legal, setLegal] = useState<'terms' | 'privacy' | null>(null);
	const submitting = useRef(false);
	const valid =
		isInvitationNameValid(values?.name) &&
		isInvitationPasswordValid(values?.password) &&
		values?.confirmation === values?.password &&
		values?.consent === true;
	const submit = async (registration: RegistrationValues) => {
		if (submitting.current || done || !token || !valid) {
			return;
		}
		submitting.current = true;
		setPending(true);
		setError('');
		try {
			await acceptInvitation({
				token,
				name: registration.name.trim(),
				password: registration.password
			});
			form.resetFields();
			setDone(true);
			// A completed invitation must not leave its bearer token in browser history.
			window.history.replaceState(null, '', '/login/invitation');
		} catch (error) {
			if (
				error instanceof InvitationAcceptanceError &&
				[400, 404, 410].includes(error.status)
			) {
				setInvalid(true);
			} else {
				setError(
					error instanceof InvitationAcceptanceError
						? error.message
						: 'Не удалось отправить, попробуйте ещё раз'
				);
			}
		} finally {
			submitting.current = false;
			setPending(false);
		}
	};
	if (done) {
		return <InvitationResult success />;
	}
	if (!token || invalid) {
		return <InvitationResult />;
	}
	return (
		<>
			{children}
			<Card className={styles.card}>
				<h2>Присоединиться к команде</h2>
				<p className={styles.lead}>Пара деталей — и можно начинать.</p>
				<Form
					form={form}
					name="invitation"
					layout="vertical"
					onFinish={submit}
					requiredMark={false}
					disabled={pending}
					aria-busy={pending}
				>
					<Form.Item
						name="name"
						label="Имя"
						validateTrigger="onBlur"
						rules={[
							{
								validator: (_, value: string) =>
									isInvitationNameValid(value)
										? Promise.resolve()
										: Promise.reject(
											new Error('Укажите имя: от 2 до 100 символов.')
										)
							}
						]}
					>
						<Input autoComplete="name" placeholder="Как к вам обращаться" />
					</Form.Item>
					<Form.Item
						name="password"
						label="Пароль"
						validateTrigger="onBlur"
						extra={
							<span id="invitation-password-hint">
								Минимум 8 символов, максимум 72 байта UTF-8. Кириллица обычно
								занимает 2 байта на символ.
							</span>
						}
						rules={[
							{
								validator: (_, value: string) =>
									isInvitationPasswordValid(value)
										? Promise.resolve()
										: Promise.reject(
											new Error(
												'Минимум 8 символов, максимум 72 байта UTF-8.'
											)
										)
							}
						]}
					>
						<InvitationPassword />
					</Form.Item>
					<Form.Item
						name="confirmation"
						label="Повторите пароль"
						dependencies={['password']}
						rules={[
							{ required: true, message: 'Повторите пароль.' },
							{
								validator: (_, value: string) =>
									!value || value === form.getFieldValue('password')
										? Promise.resolve()
										: Promise.reject(new Error('Пароли должны совпадать.'))
							}
						]}
					>
						<Input.Password autoComplete="new-password" />
					</Form.Item>
					<div className={styles.consent}>
						<Form.Item
							name="consent"
							valuePropName="checked"
							rules={[
								{
									validator: (_, value: boolean) =>
										value
											? Promise.resolve()
											: Promise.reject(
												new Error('Необходимо согласие с условиями.')
											)
								}
							]}
						>
							<Checkbox>
								Я согласен с условиями и политикой конфиденциальности
							</Checkbox>
						</Form.Item>
						<div className={styles.legalLinks}>
							<Button type="link" onClick={() => setLegal('terms')}>
								Условия использования
							</Button>
							<Button type="link" onClick={() => setLegal('privacy')}>
								Политика конфиденциальности
							</Button>
						</div>
					</div>
					{error && (
						<Alert
							className={styles.error}
							title={error}
							type="error"
							showIcon
							role="alert"
						/>
					)}
					<Button
						className={styles.submit}
						htmlType="submit"
						type="primary"
						block
						loading={pending}
						disabled={!valid || done}
					>
						Принять приглашение и зарегистрироваться
					</Button>
					<p className={styles.footnote}>
						Ссылка одноразовая и действует 7 дней
					</p>
				</Form>
			</Card>
			<aside className={styles.support}>
				<div>
					<strong>Есть вопросы по задаче?</strong>
					<p>Ответьте на исходное письмо с приглашением.</p>
				</div>
				<a href="/login">Уже есть аккаунт? Войти →</a>
			</aside>
			<InvitationLegal document={legal} onClose={() => setLegal(null)} />
		</>
	);
}
