import { Button } from 'antd';
import type { TaskActivity as Activity } from '@/api/types/task-activity.types';
import eventText from './eventText';
import styles from './TaskActivityEvents.module.css';

/** Render activity entries with only the actions authorized by the API. */
export default function TaskActivityEvents({
	events,
	saving,
	onPermit,
	onEdit
}: {
	events: Activity[];
	saving: boolean;
	onPermit: (event: Activity) => void;
	onEdit: (event: Activity) => void;
}) {
	return (
		<ol className={styles.events}>
			{events.map((event) => (
				<li key={event.id} className={styles.event}>
					<div>
						<strong>{event.actor_name}</strong> ·{' '}
						<time dateTime={event.created_at}>
							{new Date(event.created_at).toLocaleString('ru-RU')}
						</time>
					</div>
					<p className={styles.text}>{eventText(event)}</p>
					{event.can_allow_hours_edit && (
						<Button disabled={saving} onClick={() => onPermit(event)}>
							Разрешить исправление часов
						</Button>
					)}
					{event.can_edit_hours && (
						<Button disabled={saving} onClick={() => onEdit(event)}>
							Поправить часы
						</Button>
					)}
				</li>
			))}
		</ol>
	);
}
