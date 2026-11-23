'use client';

import { useState } from 'react';
import { useRouter } from 'next/navigation';
import { Button, Tag, message } from 'antd';
import { useQueryClient } from '@tanstack/react-query';
import { TenantRole } from '@/api/types/user.types';
import markEstimationFailed from '@/api/requests/task/mark_estimation_failed/client/req';

/** Let internal users flag an estimate; show the marker after successful persistence. */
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
	const [saved, setSaved] = useState(false);
	const [saving, setSaving] = useState(false);
	if (role !== TenantRole.OWNER && role !== TenantRole.TEAM) {
		return null;
	}
	if (failed || saved) {
		return <Tag color="warning">Неудачная оценка</Tag>;
	}
	const submit = async () => {
		setSaving(true);
		try {
			await markEstimationFailed(taskId);
			setSaved(true);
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
