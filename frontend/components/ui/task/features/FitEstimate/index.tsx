'use client';

import { useState } from 'react';
import { Alert, Button, Input, InputNumber, Space, Typography } from 'antd';
import fitEstimate from '@/api/requests/task/fit_estimate/client/req';
import type {
	FitEstimateRequest,
	FitEstimateResponse
} from '@/api/requests/task/fit_estimate/types';
import type { Executor } from '@/entities/executor.interface';
import RequestError from '@/api/utils/error';
import useQualificationEnabled from '@/hooks/useQualificationEnabled';
import FitQualificationControls from '../FitQualificationControls';
import FitQualificationSummary from '../FitQualificationSummary';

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
	const qualificationEnabled = useQualificationEnabled();
	const [qualification, setQualification] =
		useState<FitEstimateRequest['qualification']>();
	const [requirements, setRequirements] = useState<
		{ role: string; count: number }[]
	>([]);
	const [loading, setLoading] = useState(false);
	const [error, setError] = useState('');
	const [preview, setPreview] = useState<{
		snapshot: string;
		result: FitEstimateResponse;
	} | null>(null);
	const request: FitEstimateRequest = {
		...(qualificationEnabled && qualification ? { qualification } : {}),
		role_requirements: requirements.map((item) => ({
			...item,
			role: item.role.trim()
		})),
		task_id: taskId,
		version,
		project_id: projectId,
		estimated_hours: String(hours ?? 0),
		estimated_budget: String(budget ?? 0),
		draft_executors: assignees
			.filter((assignee) => taskId == null || assignee.id == null)
			.map((assignee) => ({
				user_id: assignee.userId,
				role_in_task: assignee.roleInTask,
				planned: String(assignee.planned ?? 0)
			}))
	};
	const snapshot = JSON.stringify({ request, assignees });
	const result = preview?.snapshot === snapshot ? preview.result : null;
	const apply = () => {
		if (!result) {
			return;
		}
		onApply(
			result.additions.map((item) => ({
				userId: item.user_id,
				userName: item.name,
				login: item.login,
				email: item.email,
				roleInTask: item.role_in_task,
				isActive: item.is_active,
				hourlyRate: item.hourly_rate,
				planned: Number(item.planned),
				hours: Number(item.hours)
			}))
		);
		setPreview(null);
	};
	const calculate = async () => {
		setLoading(true);
		setError('');
		setPreview(null);
		try {
			setPreview({ snapshot, result: await fitEstimate(request) });
		} catch (cause) {
			if (cause instanceof RequestError && cause.statusCode === 409) {
				setError('Задача изменилась — обновите страницу и повторите подбор');
			} else if (cause instanceof RequestError && cause.statusCode === 422) {
				setError(
					request.qualification
						? 'Не хватает исполнителей с нужной ролью и квалификацией или оставшихся часов. Проверьте допуск, роли, количество и план'
						: 'Не хватает исполнителей выбранных ролей или оставшихся часов. Проверьте роль, количество и план'
				);
			} else {
				setError(
					'Не удалось подобрать исполнителей. Проверьте ставки и повторите попытку'
				);
			}
		} finally {
			setLoading(false);
		}
	};
	return (
		<Space orientation="vertical">
			{qualificationEnabled && (
				<FitQualificationControls
					value={qualification}
					onChange={setQualification}
					disabled={disabled}
				/>
			)}
			{requirements.map((item, index) => (
				<Space key={index} wrap>
					<Input
						aria-label={`Роль ${index + 1}`}
						placeholder="Роль в проекте"
						maxLength={15}
						value={item.role}
						disabled={disabled}
						onChange={(event) =>
							setRequirements(
								requirements.map((row, position) =>
									position === index
										? { ...row, role: event.target.value }
										: row
								)
							)
						}
					/>
					<InputNumber
						aria-label={`Количество ${index + 1}`}
						min={1}
						precision={0}
						value={item.count}
						disabled={disabled}
						onChange={(count) =>
							setRequirements(
								requirements.map((row, position) =>
									position === index ? { ...row, count: count ?? 0 } : row
								)
							)
						}
					/>
					<Button
						disabled={disabled}
						onClick={() =>
							setRequirements(
								requirements.filter((_, position) => position !== index)
							)
						}
					>
						Удалить роль {index + 1}
					</Button>
				</Space>
			))}
			<Button
				disabled={disabled}
				onClick={() =>
					setRequirements([...requirements, { role: '', count: 1 }])
				}
			>
				Добавить роль
			</Button>
			<Button
				onClick={calculate}
				loading={loading}
				disabled={
					disabled ||
					hours == null ||
					budget == null ||
					requirements.some((item) => !item.role.trim() || item.count < 1)
				}
			>
				Подобрать исполнителей под план
			</Button>
			<Typography.Text type="secondary">
				Роль должна совпадать со ставкой проекта (для общей ставки — executor).
				Количество относится к новым назначениям. Часы и ставки добавленных
				исполнителей сохраняются. Новые назначения будут сохранены вместе с
				задачей.
			</Typography.Text>
			{error && <Alert type="error" title={error} showIcon />}
			{result && (
				<>
					<Alert
						type={result.exact ? 'success' : 'warning'}
						showIcon
						title={
							result.exact
								? 'План совпадает с оценкой'
								: 'Точное совпадение не найдено'
						}
						description={`Итого: ${Number(result.planned_hours)} ч, ${Number(result.planned_budget).toLocaleString('ru-RU')} ₽. Отклонение: ${Number(result.hours_delta)} ч, ${Number(result.budget_delta).toLocaleString('ru-RU')} ₽.`}
					/>
					{result.additions.map((item) => (
						<Typography.Text key={item.user_id}>
							{item.name} · {item.role_in_task}: {Number(item.planned)} ч ×{' '}
							{item.hourly_rate} ₽/ч
							{qualificationEnabled && item.qualification && (
								<FitQualificationSummary value={item.qualification} />
							)}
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
