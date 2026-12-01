import type { TaskActivity as Activity } from '@/api/types/task-activity.types';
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

/** Format a persisted activity event for display. */
export default function eventText(event: Activity): string {
	if (event.kind === 'planned_hours_review') {
		const decisions: Record<string, string> = {
			pending: 'Оспорены плановые часы',
			accepted: 'Часы приняты',
			meeting: 'Нужна совместная встреча'
		};
		return `${decisions[String(event.details.status)] ?? 'Согласование часов'}: ${event.details.base} → ${event.details.hours} ч · Исполнитель #${event.details.user_id} — ${event.details.reason}`;
	}
	if (event.kind === 'hours_added') {
		return `Добавлено часов: ${event.details.hours} · Исполнитель #${event.details.user_id}${event.details.local_started_at ? ` · Местное начало: ${event.details.local_started_at.replace('T', ' ')}` : ''}${event.details.edit_allowed ? ' · Исправление разрешено' : ''}`;
	}
	if (event.kind === 'hours_corrected') {
		return `Исправлены часы: ${event.details.from} → ${event.details.to}${event.details.local_started_at ? ` · Местное начало: ${event.details.from_local_started_at?.replace('T', ' ') ?? 'не указано'} → ${event.details.local_started_at.replace('T', ' ')}` : ''}`;
	}
	if (event.kind === 'estimation_failed') {
		return `Отмечена неудачная оценка${event.details.reason ? ` — ${event.details.reason}` : ''}`;
	}
	if (event.kind === 'estimation_failed_cleared') {
		return 'Снята отметка «Неудачная оценка»';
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
