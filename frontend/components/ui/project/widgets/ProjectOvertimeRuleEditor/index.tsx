'use client';

import {
	Alert,
	Button,
	Card,
	Form,
	InputNumber,
	Select,
	Typography,
	message
} from 'antd';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import getClientUsersReq from '@/api/requests/user/get_users/client/get_users.req';
import getProjectOvertimeRule from '@/api/requests/project/get_overtime_rule/client/req';
import saveProjectOvertimeRule from '@/api/requests/project/save_overtime_rule/client/req';
import type {
	ProjectOvertimeApplicationOrder,
	ProjectOvertimeRule,
	ProjectOvertimeSpecialistRule
} from '@/api/types/project-overtime-rule.types';

interface OvertimeRuleFormValues {
	specialists: ProjectOvertimeSpecialistRule[];
}

function toFormValues(
	rule: ProjectOvertimeRule | null
): OvertimeRuleFormValues {
	return { specialists: rule?.specialists ?? [] };
}

function describeApplicationOrder(
	order: ProjectOvertimeApplicationOrder
): string {
	if (order === 'cumulative') {
		return 'порог накапливается за задачу';
	}
	return 'порог сбрасывается каждый местный день';
}

function describeSavedRule(
	rule: ProjectOvertimeRule | null,
	users: { id: number; name: string }[]
): string {
	if (!rule || rule.specialists.length === 0) {
		return 'Правило не задано: переработка оплачивается по базовой ставке назначения без коэффициентов.';
	}
	const details = rule.specialists.map((specialist) => {
		const name =
			users.find((user) => user.id === specialist.user_id)?.name ??
			`ID ${specialist.user_id}`;
		return `${name}: порог ${specialist.threshold_hours} ч, коэффициент за первые часы ×${specialist.first_hours_coefficient}, за последующие ×${specialist.subsequent_hours_coefficient}; ${describeApplicationOrder(specialist.application_order)}`;
	});
	return `Сохранено: ${details.join('; ')}.`;
}

function toRulePayload(values: OvertimeRuleFormValues): ProjectOvertimeRule {
	return { specialists: values.specialists ?? [] };
}

/** Owner editor for individual overtime coefficients of project specialists. */
export default function ProjectOvertimeRuleEditor({
	projectId
}: {
	projectId: number;
}) {
	const [form] = Form.useForm<OvertimeRuleFormValues>();
	const [messageApi, holder] = message.useMessage();
	const queryClient = useQueryClient();
	const queryKey = ['project-overtime-rule', projectId];
	const rule = useQuery({
		queryKey,
		queryFn: () => getProjectOvertimeRule(projectId)
	});
	const users = useQuery({
		queryKey: ['users'],
		queryFn: () => getClientUsersReq().then((data) => data.users)
	});
	const save = useMutation({
		mutationFn: (values: ProjectOvertimeRule) =>
			saveProjectOvertimeRule(projectId, values),
		onSuccess: (_, values) => {
			const saved = values.specialists.length > 0 ? values : null;
			queryClient.setQueryData(queryKey, saved);
			messageApi.success(
				saved
					? 'Правило коэффициентов сохранено'
					: 'Правило коэффициентов отключено'
			);
		}
	});
	const specialistOptions = (users.data ?? [])
		.filter((user) => user.isActive && user.role !== 'CLIENT')
		.map((user) => ({ value: user.id, label: user.name }));

	if (rule.isPending || users.isPending) {
		return <Card loading title="Правило повышающих коэффициентов" />;
	}
	if (rule.isError) {
		return (
			<Card title="Правило повышающих коэффициентов">
				<Alert
					type="error"
					title="Не удалось загрузить правило коэффициентов"
					action={
						<Button onClick={() => void rule.refetch()}>Повторить</Button>
					}
				/>
			</Card>
		);
	}

	return (
		<Card title="Правило повышающих коэффициентов">
			{holder}
			<Typography.Paragraph type="secondary">
				Задаёт индивидуальные коэффициенты к часам переработки для выбранных
				специалистов TEAM или OWNER. Для остальных специалистов переработка
				оплачивается по базовой ставке назначения без коэффициентов.
			</Typography.Paragraph>
			<Typography.Paragraph>
				{describeSavedRule(rule.data, users.data ?? [])}
			</Typography.Paragraph>
			<Form
				key={JSON.stringify(rule.data ?? { specialists: [] })}
				form={form}
				layout="vertical"
				initialValues={toFormValues(rule.data)}
				onFinish={(values) => save.mutate(toRulePayload(values))}
				disabled={save.isPending}
			>
				{users.isError && (
					<Alert
						type="warning"
						title="Не удалось загрузить список специалистов"
					/>
				)}
				<Form.List name="specialists">
					{(fields, { add, remove }) => (
						<>
							{fields.map(({ key, name, ...rest }) => (
								<div key={key}>
									<Form.Item
										{...rest}
										name={[name, 'user_id']}
										label={`Специалист ${name + 1}`}
										rules={[
											{ required: true, message: 'Выберите специалиста' },
											{
												validator: async (_, value) => {
													const rows: ProjectOvertimeSpecialistRule[] =
														form.getFieldValue('specialists') ?? [];
													if (
														rows.some(
															(row, index) =>
																index !== name && row?.user_id === value
														)
													) {
														throw new Error(
															'Специалист уже выбран в индивидуальном правиле'
														);
													}
												}
											}
										]}
									>
										<Select
											showSearch={{ optionFilterProp: 'label' }}
											options={specialistOptions}
										/>
									</Form.Item>
									<Form.Item
										{...rest}
										name={[name, 'threshold_hours']}
										label={`Порог специалиста ${name + 1}, ч`}
										rules={[
											{ required: true, message: 'Укажите порог в часах' }
										]}
									>
										<InputNumber min={0} max={999999.99} precision={2} />
									</Form.Item>
									<Form.Item
										{...rest}
										name={[name, 'first_hours_coefficient']}
										label={`Коэффициент за первые часы специалиста ${name + 1}`}
										rules={[
											{
												required: true,
												message: 'Укажите коэффициент за первые часы'
											}
										]}
									>
										<InputNumber
											min={0.0001}
											max={9999.9999}
											precision={4}
											step={0.1}
										/>
									</Form.Item>
									<Form.Item
										{...rest}
										name={[name, 'subsequent_hours_coefficient']}
										label={`Коэффициент за последующие часы специалиста ${name + 1}`}
										rules={[
											{
												required: true,
												message: 'Укажите коэффициент за последующие часы'
											}
										]}
									>
										<InputNumber
											min={0.0001}
											max={9999.9999}
											precision={4}
											step={0.1}
										/>
									</Form.Item>
									<Form.Item
										{...rest}
										name={[name, 'application_order']}
										label={`Порядок применения специалиста ${name + 1}`}
										rules={[
											{
												required: true,
												message: 'Выберите порядок применения'
											}
										]}
									>
										<Select
											options={[
												{
													value: 'daily',
													label: 'Порог сбрасывается каждый местный день'
												},
												{
													value: 'cumulative',
													label: 'Порог накапливается за задачу'
												}
											]}
										/>
									</Form.Item>
									<Button
										danger
										onClick={() => remove(name)}
										aria-label={`Удалить правило специалиста ${name + 1}`}
									>
										Удалить
									</Button>
								</div>
							))}
							<Button
								type="dashed"
								block
								onClick={() =>
									add({
										threshold_hours: 0,
										first_hours_coefficient: 1,
										subsequent_hours_coefficient: 1,
										application_order: 'daily'
									})
								}
							>
								Добавить специалиста
							</Button>
						</>
					)}
				</Form.List>
				{save.isError && <Alert type="error" title={save.error.message} />}
				<Button type="primary" htmlType="submit" loading={save.isPending}>
					Сохранить правило
				</Button>
			</Form>
		</Card>
	);
}
