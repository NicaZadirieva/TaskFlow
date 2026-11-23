'use client';

import { Alert, Button, Card, Form, Typography, message } from 'antd';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { useState } from 'react';
import getClientUsersReq from '@/api/requests/user/get_users/client/get_users.req';
import { getProjectRates } from '@/api/requests/project/get_rates/client/req';
import { saveProjectRates } from '@/api/requests/project/save_rates/client/req';
import type { ProjectRate } from '@/api/types/project-rate.types';

import EditProjectRatesForm from '../../entities/EditProjectRatesForm';
import ProjectRatesGuide from '../../entities/ProjectRatesGuide';

export default function ProjectRatesEditor({
	projectId
}: {
	projectId: number;
}) {
	const [form] = Form.useForm<{ rates: ProjectRate[] }>();
	const [saving, setSaving] = useState(false);
	const [dirty, setDirty] = useState(false);
	const queryClient = useQueryClient();
	const currentRates = Form.useWatch('rates', form) ?? [];
	const [messageApi, holder] = message.useMessage();
	const rates = useQuery({
		queryKey: ['project-rates', projectId],
		queryFn: () => getProjectRates(projectId)
	});
	const users = useQuery({
		queryKey: ['users'],
		queryFn: () => getClientUsersReq().then((d) => d.users)
	});
	const submit = async ({ rates: values }: { rates: ProjectRate[] }) => {
		setSaving(true);
		try {
			const normalized = (values ?? []).map((rate) => ({
				...rate,
				role: rate.role.trim()
			}));
			await saveProjectRates(projectId, normalized);
			queryClient.setQueryData(['project-rates', projectId], normalized);
			form.setFieldsValue({ rates: normalized });
			setDirty(false);
			messageApi.success('Роли и ставки сохранены');
		} catch (error) {
			messageApi.error(
				error instanceof Error ? error.message : 'Не удалось сохранить ставки'
			);
		} finally {
			setSaving(false);
		}
	};
	const getRateHint = (userId?: number, role?: string) => {
		if (userId == null) {
			return 'Сначала выберите специалиста, затем укажите его роль и ставку.';
		}
		if (!role?.trim()) {
			return 'Укажите роль специалиста в задачах проекта — ставка сохраняется отдельно для каждой роли.';
		}
		const saved = rates.data?.find(
			(rate) => rate.user_id === userId && rate.role === role?.trim()
		);
		if (saved) {
			return `Сохранённая ставка для этой роли: ${saved.hourly_rate.toLocaleString('ru-RU')} ₽/ч.`;
		}
		const user = users.data?.find((user) => user.id === userId);
		if (user?.hourly_rate != null) {
			return `Для этой роли в проекте ставка ещё не задана. По умолчанию применяется ${user.hourly_rate.toLocaleString('ru-RU')} ₽/ч. Укажите и сохраните согласованную ставку вместе с ролью.`;
		}
		return 'Для этой роли нет ставки в проекте, и у специалиста нет ставки по умолчанию. Укажите ₽/ч и сохраните роль со ставкой до назначения на задачу.';
	};
	if (rates.isLoading || users.isLoading) {
		return <Card loading />;
	}
	if (rates.isError || users.isError) {
		return (
			<Card>
				<Alert
					type="error"
					title="Не удалось загрузить ставки или пользователей"
					action={
						<Button
							onClick={() => {
								void rates.refetch();
								void users.refetch();
							}}
						>
							Повторить
						</Button>
					}
				/>
			</Card>
		);
	}
	return (
		<Card title="Роли и ставки специалистов">
			{holder}
			<Typography.Paragraph type="secondary">
				Одна строка — специалист, его роль в задаче и ставка за час в этом
				проекте. Для другой роли добавьте отдельную строку.
			</Typography.Paragraph>
			<ProjectRatesGuide />
			<EditProjectRatesForm
				form={form}
				saving={saving}
				dirty={dirty}
				onDirtyChange={setDirty}
				currentRates={currentRates}
				rates={rates.data ?? []}
				users={users.data ?? []}
				onSubmit={submit}
				getRateHint={getRateHint}
			/>
		</Card>
	);
}
