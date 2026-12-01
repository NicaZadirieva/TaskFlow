'use client';

import { useState } from 'react';
import { useRouter } from 'next/navigation';
import { Button, message } from 'antd';
import { useQueryClient } from '@tanstack/react-query';
import { TenantRole } from '@/api/types/user.types';
import markEstimationFailed from '@/api/requests/task/mark_estimation_failed/client/req';
import clearEstimationFailed from '@/api/requests/task/clear_estimation_failed/client/req';

/** Let internal users set or clear an estimate flag after successful persistence. */
export default function FailedEstimation({
	taskId,
	failed,
	role
}: {
	taskId: number;
	failed?: boolean;
	role: TenantRole;
}) {
	const client = useQueryClient();
	const router = useRouter();
	const [saved, setSaved] = useState<boolean | null>(null);
	const [saving, setSaving] = useState(false);
	const marked = saved ?? failed ?? false;
	if (role !== TenantRole.OWNER) {
		return null;
	}
	const submit = async () => {
		if (saving) {
			return;
		}
		setSaving(true);
		try {
			if (marked) {
				await clearEstimationFailed(taskId);
			} else {
				await markEstimationFailed(taskId);
			}
			setSaved(!marked);
			router.refresh();
			void client.invalidateQueries({ queryKey: ['tasks'] });
		} catch (error) {
			message.error(
				error instanceof Error ? error.message : 'Не удалось отметить оценку'
			);
		} finally {
			setSaving(false);
		}
	};
	return (
		<Button
			type="text"
			aria-pressed={marked}
			style={marked ? { color: 'var(--ant-color-warning)' } : undefined}
			size="small"
			data-stop-card-click
			loading={saving}
			onClick={(event) => {
				event.stopPropagation();
				void submit();
			}}
		>
			Неудачная оценка
		</Button>
	);
}
