'use client';

import { useCallback, useEffect, useState } from 'react';
import { useQueryClient } from '@tanstack/react-query';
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
	onHoursCorrected?: (userId: number, delta: number) => void;
}) {
	const [historyFilter, setHistoryFilter] = useState('all');
	const [events, setEvents] = useState<Activity[]>([]);
	const [loading, setLoading] = useState(true);
	const [error, setError] = useState('');
	const [text, setText] = useState('');
	const [saving, setSaving] = useState(false);
	const [reload, setReload] = useState(0);
	const [editing, setEditing] = useState<Activity | null>(null);
	const [hours, setHours] = useState<number | null>(null);
	const queryClient = useQueryClient();
	const router = useRouter();
	const changeEntry = async (event: Activity, correction: boolean) => {
		if (
			saving ||
			(correction && (hours === null || !Number.isFinite(hours) || hours < 0))
		) {
			return;
		}
		setSaving(true);
		try {
			if (correction) {
				await correctHoursEntry(taskId, event.id, hours!);
				onHoursCorrected?.(
					event.details.user_id!,
					hours! - Number(event.details.hours)
				);
			} else {
				await permitHoursEdit(taskId, event.id);
			}
			setEditing(null);
			setReload((value) => value + 1);
			void queryClient.invalidateQueries({ queryKey: ['tasks'] });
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
	useEffect(() => {
		let active = true;
		getTaskActivity(taskId)
			.then((data) => {
				if (active) {
					setEvents(data);
					setError('');
				}
			})
			.catch((failure: unknown) => {
				if (active) {
					setError(
						failure instanceof Error
							? failure.message
							: 'Не удалось загрузить историю'
					);
				}
			})
			.finally(() => {
				if (active) {
					setLoading(false);
				}
			});
		return () => {
			active = false;
		};
	}, [taskId, version, assignments, reload]);
	const submit = useCallback(async () => {
		setSaving(true);
		try {
			await addTaskComment(taskId, text.trim());
			setText('');
			setReload((value) => value + 1);
		} catch (failure) {
			setError(
				failure instanceof Error
					? failure.message
					: 'Не удалось отправить комментарий'
			);
		} finally {
			setSaving(false);
		}
	}, [taskId, text]);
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
				onSave={() => {
					if (editing) {
						void changeEntry(editing, true);
					}
				}}
			/>
			{error && (
				<Alert
					type="error"
					title={error}
					action={
						<Button onClick={() => setReload((value) => value + 1)}>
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
										description="Записей пока нет"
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
									}}
								/>
								{section.key === 'comments' && (
									<AddTaskComment
										text={text}
										onTextChange={setText}
										saving={saving}
										loading={loading}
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
