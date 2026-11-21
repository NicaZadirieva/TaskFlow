'use client';

import { useState } from 'react';
import { Alert, Button, Space, Typography } from 'antd';
import fitEstimate from '@/api/requests/task/fit_estimate/client/req';
import type {
	FitEstimateRequest,
	FitEstimateResponse
} from '@/api/requests/task/fit_estimate/types';
import type { Executor } from '@/entities/executor.interface';
import RequestError from '@/api/utils/error';

/** Preview a fit for the current form and append new assignees only after applying. */
export default function FitEstimate({
	taskId,
	version,
	projectId,
	hours,
	budget,
	assignees,
	onApply,
	disabled = false
}: {
	taskId?: number;
	version?: number;
	projectId?: number | null;
	hours?: number;
	budget?: number;
	assignees: Executor[];
	onApply: (additions: Executor[]) => void;
	disabled?: boolean;
}) {
	const [loading, setLoading] = useState(false);
	const [error, setError] = useState('');
	const [preview, setPreview] = useState<{
		snapshot: string;
		result: FitEstimateResponse;
	} | null>(null);
	const request: FitEstimateRequest = {
		task_id: taskId,
		version,
		project_id: projectId,
		estimated_hours: String(hours ?? 0),
		estimated_budget: String(budget ?? 0),
		draft_executors: assignees
			.filter((assignee) => taskId == null || assignee.id == null)
			.map((assignee) => ({
				user_id: assignee.user_id,
				role_in_task: assignee.role_in_task,
				planned: String(assignee.planned ?? 0)
			}))
	};
	const snapshot = JSON.stringify({ request, assignees });
	const result = preview?.snapshot === snapshot ? preview.result : null;
	const apply = () => {
		if (!result) {
			return;
		}
		onApply(result.additions.map((item) => ({
			...item,
			user_name: item.name,
			planned: Number(item.planned),
			hours: Number(item.hours)
		})));
		setPreview(null);
	};
	const calculate = async () => {
		setLoading(true);
		setError('');
		setPreview(null);
		try {
			setPreview({ snapshot, result: await fitEstimate(request) });
		} catch (cause) {
			setError(cause instanceof RequestError && cause.statusCode === 409
				? 'Задача изменилась — обновите страницу и повторите подбор'
				: 'Не удалось подобрать исполнителей. Проверьте ставки и повторите попытку');
		} finally {
			setLoading(false);
		}
	};
	return (
		<Space orientation="vertical">
			<Button
				onClick={calculate}
				loading={loading}
				disabled={disabled || hours == null || budget == null}
			>
				Подобрать исполнителей под план
			</Button>
			<Typography.Text type="secondary">
				Часы и ставки добавленных исполнителей сохраняются.
				Новые назначения будут сохранены вместе с задачей.
			</Typography.Text>
			{error && <Alert type="error" title={error} showIcon />}
			{result && (
				<>
					<Alert
						type={result.exact ? 'success' : 'warning'}
						showIcon
						title={result.exact ? 'План совпадает с оценкой' : 'Точное совпадение не найдено'}
						description={
							`Итого: ${Number(result.planned_hours)} ч, ${Number(result.planned_budget).toLocaleString('ru-RU')} ₽. Отклонение: ${Number(result.hours_delta)} ч, ${Number(result.budget_delta).toLocaleString('ru-RU')} ₽.`
						}
					/>
					{result.additions.map((item) => (
						<Typography.Text key={item.user_id}>
							{item.name} · {item.role_in_task}: {Number(item.planned)} ч × {item.hourly_rate} ₽/ч
						</Typography.Text>
					))}
					{result.additions.length > 0 && (
						<Button disabled={disabled} onClick={apply}>
							Применить подбор
						</Button>
					)}
				</>
			)}
		</Space>
	);
}
