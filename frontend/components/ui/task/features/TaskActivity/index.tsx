'use client';

import { useCallback, useState } from 'react';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { useRouter } from 'next/navigation';
import permitHoursEdit from '@/api/requests/executor/permit_hours_edit/client/req';
import correctHoursEntry from '@/api/requests/executor/correct_hours_entry/client/req';
import getTaskActivity from '@/api/requests/task/get_activity/client/req';
import addTaskComment from '@/api/requests/task/add_comment/client/req';

import { Alert, Button, Card, Empty, Spin, Tabs } from 'antd';
import type { TaskActivity as Activity } from '@/api/types/task-activity.types';
import CorrectActivityHours from '../CorrectActivityHours';
import TaskHistoryFilter from '../TaskHistoryFilter';
import AddTaskComment from '../AddTaskComment';
import TaskActivityEvents from '../TaskActivityEvents';
import styles from './index.module.css';
import cn from 'classnames';
import useOnline from '@/hooks/useOnline';

/** Display persisted comments and task history, with retry on loading errors. */
export default function TaskActivity({
	taskId,
	version,
	assignments,
	onHoursCorrected,
	className
}: {
	taskId: number;
	version?: number;
	assignments?: string;
	className?: string;
	onHoursCorrected?: (userId: number, delta: number, assignmentId?: number) => void;
}) {
	const [historyFilter, setHistoryFilter] = useState('all');
	const online = useOnline();
	const activity = useQuery({
		queryKey: ['task-activity', taskId, version, assignments],
		queryFn: () => getTaskActivity(taskId),
		gcTime: Infinity,
		refetchOnMount: true,
		retry: false
	});
	const events = activity.data ?? [];
	const loading = activity.isLoading && online;
	const [error, setError] = useState('');
	const [text, setText] = useState('');
	const [saving, setSaving] = useState(false);
	const [editing, setEditing] = useState<Activity | null>(null);
	const [localStartedAt, setLocalStartedAt] = useState('');
	const [hours, setHours] = useState<number | null>(null);
	const queryClient = useQueryClient();
	const router = useRouter();
	const changeEntry = async (event: Activity, correction: boolean) => {
		if (
			saving ||
			!online ||
			(correction &&
				(hours === null ||
					!Number.isFinite(hours) ||
					hours < 0 ||
					hours > 24 ||
					!localStartedAt))
		) {
			return;
		}
		setSaving(true);
		try {
			if (correction) {
				await correctHoursEntry(taskId, event.id, hours!, localStartedAt);
				onHoursCorrected?.(
					event.details.user_id!,
					hours! - Number(event.details.hours),
					event.details.assignment_id
				);
			} else {
				await permitHoursEdit(taskId, event.id);
			}
			setEditing(null);
			void queryClient.invalidateQueries({
				queryKey: ['task-activity', taskId]
			});
			void queryClient.invalidateQueries({ queryKey: ['tasks'] });
			void queryClient.invalidateQueries({ queryKey: ['deadline-warnings'] });
			void queryClient.invalidateQueries({ queryKey: ['overtime-warnings'] });
			void queryClient.invalidateQueries({ queryKey: ['task', taskId] });
			router.refresh();
		} catch (failure) {
			setError(
				failure instanceof Error ? failure.message : 'Не удалось изменить часы'
			);
		} finally {
			setSaving(false);
		}
	};
	const submit = useCallback(async () => {
		if (!online || saving || !text.trim()) {
			return;
		}
		setSaving(true);
		try {
			await addTaskComment(taskId, text.trim());
			setText('');
			void queryClient.invalidateQueries({
				queryKey: ['task-activity', taskId]
			});
		} catch (failure) {
			setError(
				failure instanceof Error
					? failure.message
					: 'Не удалось отправить комментарий'
			);
		} finally {
			setSaving(false);
		}
	}, [taskId, text, online, saving, queryClient]);
	const sections = [
		{
			key: 'comments',
			label: 'Комментарии',
			filter: (event: Activity) => event.kind === 'comment'
		},
		{
			key: 'history',
			label: 'История',
			filter: (event: Activity) =>
				event.kind !== 'comment' &&
				(historyFilter === 'all' ||
					(historyFilter === 'assignments'
						? ['assigned', 'removed', 'reassigned'].includes(event.kind)
						: event.kind === historyFilter))
		}
	];
	return (
		<Card title="Обсуждение и история" className={cn(styles.card, className)}>
			<CorrectActivityHours
				editing={editing}
				onClose={() => setEditing(null)}
				saving={saving}
				hours={hours}
				onHoursChange={setHours}
				localStartedAt={localStartedAt}
				onLocalStartedAtChange={setLocalStartedAt}
				onSave={() => {
					if (editing) {
						void changeEntry(editing, true);
					}
				}}
			/>
			{(error || activity.isError) && (
				<Alert
					type="error"
					title={
						error || activity.error?.message || 'Не удалось загрузить историю'
					}
					action={
						<Button
							onClick={() => {
								setError('');
								void activity.refetch();
							}}
						>
							Повторить
						</Button>
					}
				/>
			)}
			<Spin spinning={loading}>
				<Tabs
					items={sections.map((section) => ({
						key: section.key,
						label: section.label,
						children: (
							<>
								{section.key === 'history' && (
									<TaskHistoryFilter
										value={historyFilter}
										onChange={setHistoryFilter}
									/>
								)}
								{events.filter(section.filter).length === 0 && (
									<Empty
										description={
											!online && !activity.data
												? 'Нет сохранённых записей. Подключитесь к сети для загрузки.'
												: 'Записей пока нет'
										}
										image={Empty.PRESENTED_IMAGE_SIMPLE}
									/>
								)}
								<TaskActivityEvents
									events={events.filter(section.filter)}
									saving={saving}
									onPermit={(event) => void changeEntry(event, false)}
									onEdit={(event) => {
										setEditing(event);
										setHours(Number(event.details.hours));
										setLocalStartedAt(event.details.local_started_at ?? '');
									}}
								/>
								{section.key === 'comments' && (
									<AddTaskComment
										text={text}
										onTextChange={setText}
										saving={saving}
										loading={loading || !online}
										onSubmit={submit}
									/>
								)}
							</>
						)
					}))}
				/>
			</Spin>
		</Card>
	);
}
