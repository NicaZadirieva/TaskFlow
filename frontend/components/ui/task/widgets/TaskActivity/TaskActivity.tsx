'use client';

import { useCallback, useEffect, useState } from 'react';
import {
	Alert,
	Button,
	Card,
	Empty,
	Input,
	InputNumber,
	Modal,
	Select,
	Space,
	Spin,
	Tabs
} from 'antd';
import { useQueryClient } from '@tanstack/react-query';
import { useRouter } from 'next/navigation';
import permitHoursEdit from '@/api/requests/executor/permit_hours_edit/client/req';
import correctHoursEntry from '@/api/requests/executor/correct_hours_entry/client/req';
import type { TaskActivity as Activity } from '@/api/types/task-activity.types';
import getTaskActivity from '@/api/requests/task/get_activity/client/req';
import addTaskComment from '@/api/requests/task/add_comment/client/req';
import styles from './index.module.css';
import cn from 'classnames';

const statuses: Record<string, string> = {
	BACKLOG: 'Бэклог',
	OPEN: 'Открыта',
	IN_PROGRESS: 'В работе',
	DONE: 'Выполнена'
};
const actions: Record<string, string> = {
	assigned: 'Назначен исполнитель',
	removed: 'Снят исполнитель',
	reassigned: 'Возвращён исполнитель'
};

function eventText(event: Activity): string {
	if (event.kind === 'hours_added') {
		return `Добавлено часов: ${event.details.hours} · Исполнитель #${event.details.user_id}${event.details.edit_allowed ? ' · Исправление разрешено' : ''}`;
	}
	if (event.kind === 'hours_corrected') {
		return `Исправлены часы: ${event.details.from} → ${event.details.to}`;
	}
	if (event.kind === 'estimation_failed') {
		return 'Отмечена неудачная оценка';
	}
	if (event.kind === 'comment') {
		return event.details.text ?? '';
	}
	if (event.kind === 'status') {
		const previous = event.details.from
			? `${statuses[event.details.from] ?? event.details.from} → `
			: 'Начальный статус: ';
		return `${previous}${statuses[event.details.to ?? ''] ?? event.details.to}`;
	}
	const person = event.details.name ?? `#${event.details.user_id}`;
	const reason = event.details.reason ? ` — ${event.details.reason}` : '';
	return `${actions[event.kind]}: ${person} (${event.details.role})${reason}`;
}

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
				onHoursCorrected?.(event.details.user_id!, hours! - Number(event.details.hours));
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
			<Modal
				open={editing !== null}
				title="Поправить часы"
				okText="Сохранить"
				cancelText="Отмена"
				onCancel={() => {
					if (!saving) {
						setEditing(null);
					}
				}}
				onOk={() => {
					if (editing) {
						void changeEntry(editing, true);
					}
				}}
				confirmLoading={saving}
				okButtonProps={{ disabled: hours === null || hours < 0 }}
				cancelButtonProps={{ disabled: saving }}
			>
				<Space.Compact>
					<InputNumber
						aria-label="Исправленное количество часов"
						min={0}
						max={9999.99}
						precision={2}
						value={hours}
						onChange={setHours}
						disabled={saving}
					>
						ч
					</InputNumber>
				</Space.Compact>
				
			</Modal>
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
									<Select
										aria-label="Тип события"
										className={styles.filter}
										value={historyFilter}
										onChange={setHistoryFilter}
										options={[
											{ value: 'all', label: 'Все события' },
											{ value: 'status', label: 'Статусы' },
											{ value: 'hours_added', label: 'Добавленные часы' },
											{ value: 'hours_corrected', label: 'Исправления часов' },
											{ value: 'assignments', label: 'Исполнители' },
											{ value: 'estimation_failed', label: 'Оценки' }
										]}
									/>
								)}
								{events.filter(section.filter).length === 0 && (
									<Empty
										description="Записей пока нет"
										image={Empty.PRESENTED_IMAGE_SIMPLE}
									/>
								)}
								<ol className={styles.events}>
									{events.filter(section.filter).map((event) => (
										<li key={event.id} className={styles.event}>
											<div>
												<strong>{event.actor_name}</strong> ·{' '}
												<time dateTime={event.created_at}>
													{new Date(event.created_at).toLocaleString('ru-RU')}
												</time>
											</div>
											<p className={styles.text}>{eventText(event)}</p>
											{event.can_allow_hours_edit && (
												<Button
													disabled={saving}
													onClick={() => void changeEntry(event, false)}
												>
													Разрешить исправление часов
												</Button>
											)}
											{event.can_edit_hours && (
												<Button
													disabled={saving}
													onClick={() => {
														setEditing(event);
														setHours(Number(event.details.hours));
													}}
												>
													Поправить часы
												</Button>
											)}
										</li>
									))}
								</ol>
								{section.key === 'comments' && (
									<div className={styles.form}>
										<Input.TextArea
											aria-label="Комментарий"
											placeholder="Напишите комментарий"
											value={text}
											onChange={(event) => setText(event.target.value)}
											maxLength={10000}
											autoSize={{ minRows: 2, maxRows: 6 }}
											disabled={saving}
										/>
										<Button
											type="primary"
											onClick={submit}
											loading={saving}
											disabled={!text.trim() || loading}
										>
											Отправить комментарий
										</Button>
									</div>
								)}
							</>
						)
					}))}
				/>
			</Spin>
		</Card>
	);
}
