'use client';

import { useCallback, useEffect, useState } from 'react';
import { Alert, Button, Card, Empty, Input, Spin, Tabs } from 'antd';
import type { TaskActivity as Activity } from '@/api/types/task-activity.types';
import getTaskActivity from '@/api/requests/task/get_activity/client/req';
import addTaskComment from '@/api/requests/task/add_comment/client/req';
import styles from './index.module.css';

const statuses: Record<string, string> = { BACKLOG: 'Бэклог', OPEN: 'Открыта', IN_PROGRESS: 'В работе', DONE: 'Выполнена' };
const actions: Record<string, string> = { assigned: 'Назначен исполнитель', removed: 'Снят исполнитель', reassigned: 'Возвращён исполнитель' };

function eventText(event: Activity): string {
	if (event.kind === 'estimation_failed') {
		return 'Оценка неверна';
	}
	if (event.kind === 'comment') {
		return event.details.text ?? '';
	}
	if (event.kind === 'status') {
		const previous = event.details.from ? `${statuses[event.details.from] ?? event.details.from} → ` : 'Начальный статус: ';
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
	assignments
}: {
	taskId: number;
	version?: number;
	assignments?: string;
}) {
	const [events, setEvents] = useState<Activity[]>([]);
	const [loading, setLoading] = useState(true);
	const [error, setError] = useState('');
	const [text, setText] = useState('');
	const [saving, setSaving] = useState(false);
	const [reload, setReload] = useState(0);
	useEffect(() => {
		let active = true;
		getTaskActivity(taskId).then((data) => {
			if (active) {
				setEvents(data);
				setError('');
			}
		}).catch((failure: unknown) => {
			if (active) {
				setError(failure instanceof Error ? failure.message : 'Не удалось загрузить историю');
			}
		}).finally(() => {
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
			setError(failure instanceof Error ? failure.message : 'Не удалось отправить комментарий');
		} finally {
			setSaving(false);
		}
	}, [taskId, text]);
	const sections = [
		{ key: 'comments', label: 'Комментарии', filter: (event: Activity) => event.kind === 'comment' },
		{ key: 'statuses', label: 'История статусов', filter: (event: Activity) => event.kind === 'status' },
		{ key: 'assignments', label: 'История исполнителей', filter: (event: Activity) => ['assigned', 'removed', 'reassigned'].includes(event.kind) },
		{ key: 'estimates', label: 'История оценок', filter: (event: Activity) => event.kind === 'estimation_failed' },
	];
	return <Card title="Обсуждение и история" className={styles.card}>
		{error && <Alert type="error" title={error} action={<Button onClick={() => setReload((value) => value + 1)}>Повторить</Button>} />}
		<Spin spinning={loading}>
			<Tabs items={sections.map((section) => ({ key: section.key, label: section.label, children: <>
				{events.filter(section.filter).length === 0 && <Empty description="Записей пока нет" image={Empty.PRESENTED_IMAGE_SIMPLE} />}
				<ol className={styles.events}>{events.filter(section.filter).map((event) => <li key={event.id} className={styles.event}>
					<div><strong>{event.actor_name}</strong> · <time dateTime={event.created_at}>{new Date(event.created_at).toLocaleString('ru-RU')}</time></div>
					<p className={styles.text}>{eventText(event)}</p>
				</li>)}</ol>
				{section.key === 'comments' && <div className={styles.form}>
					<Input.TextArea aria-label="Комментарий" placeholder="Напишите комментарий" value={text} onChange={(event) => setText(event.target.value)} maxLength={10000} showCount rows={3} disabled={saving} />
					<Button type="primary" onClick={submit} loading={saving} disabled={!text.trim() || loading}>Отправить комментарий</Button>
				</div>}
			</> }))} />
		</Spin>
	</Card>;
}
