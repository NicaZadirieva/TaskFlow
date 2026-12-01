'use client';
import { EyeInvisibleOutlined, EyeTwoTone } from '@ant-design/icons';
import { Button, Form, Input, Select, notification } from 'antd';
import { LoginTenant } from '@/api/requests/login/login.types';
import { useRouter } from 'next/navigation';
import { useState } from 'react';
import { Controller, SubmitHandler, useForm, useWatch } from 'react-hook-form';
import TitledForm from '../../components/ui/shared/form/form';
import { getFormErrorMessage } from '../../utils/getFormErrorMessage';
import { loginAction } from './api/actions';
import styles from './index.module.css';
import LoginFormData from './login_form.interface';

export default function LoginPage() {
	const router = useRouter();
	const [api, contextHolder] = notification.useNotification();
	const { handleSubmit, control } = useForm<LoginFormData>({
		defaultValues: {
			email: '',
			password: ''
		}
	});
	const [isSubmitting, setSubmitting] = useState<boolean>(false);
	const [tenants, setTenants] = useState<LoginTenant[]>([]);
	const [tenantId, setTenantId] = useState<number>();
	const [credentials, setCredentials] = useState<LoginFormData>();
	const [email, password] = useWatch({ control, name: ['email', 'password'] });
	const showTenants = tenants.length > 0 && credentials?.email === email && credentials?.password === password;

	const onSubmit: SubmitHandler<LoginFormData> = async (data) => {
		setSubmitting(true);

		try {
			const unchanged = credentials?.email === data.email && credentials?.password === data.password;
			const result = await loginAction(data.email, data.password, unchanged ? tenantId : undefined);
			if ('tenants' in result && result.tenants) {
				setTenants(result.tenants);
				setCredentials(data);
				setTenantId(undefined);
				return;
			}
			if (!result.success) {
				api.error({ description: result.error });
				return;
			}
			router.replace(result.redirectTo);
		} catch {
			api.error({
				description: 'Не удалось выполнить вход. Попробуйте ещё раз.'
			});
		} finally {
			setSubmitting(false);
		}
	};

	return (
		<>
			{contextHolder}
			<div className={styles['form-container']}>
				<TitledForm
					onSubmit={handleSubmit(onSubmit)}
					title={'Вход в систему'}
					className={styles['form']}
				>
					<Controller
						name="email"
						control={control}
						rules={{
							required: 'Email обязателен',
							pattern: {
								value: /\S+@\S+\.\S+/,
								message: 'Введите корректный email'
							}
						}}
						render={({ field, fieldState: { error } }) => (
							<Form.Item
								validateStatus={error ? 'error' : ''}
								help={error ? getFormErrorMessage(error) : ' '}
								required
							>
								<Input
									{...field}
									type="email"
									placeholder="email"
									size="large"
								/>
							</Form.Item>
						)}
					/>
					<Controller
						name="password"
						control={control}
						rules={{
							required: 'Пароль обязателен',
							minLength: { value: 6, message: 'Минимум 6 символов' }
						}}
						render={({ field, fieldState: { error } }) => (
							<Form.Item
								validateStatus={error ? 'error' : ''}
								help={error ? getFormErrorMessage(error) : ' '}
								required
							>
								<Input.Password
									{...field}
									placeholder="Пароль"
									size="large"
									iconRender={(visible) =>
										visible ? <EyeTwoTone /> : <EyeInvisibleOutlined />
									}
								/>
							</Form.Item>
						)}
					/>

					{showTenants && (
						<Form.Item label="Организация">
							<Select
								aria-label="Организация"
								placeholder="Выберите организацию"
								value={tenantId}
								onChange={setTenantId}
								options={tenants.map((tenant) => ({
									value: tenant.tenant_id,
									label: `${tenant.name} (${tenant.slug})`
								}))}
							/>
						</Form.Item>
					)}
					<Button
						type="primary"
						htmlType="submit"
						block
						size="large"
						loading={isSubmitting}
						disabled={showTenants && tenantId === undefined}
					>
						{isSubmitting ? 'Вход...' : 'Войти'}
					</Button>
				</TitledForm>
			</div>
		</>
	);
}
