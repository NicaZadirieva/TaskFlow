'use client';
import { Alert, Button, Pagination, Spin } from 'antd';
import Link from 'next/link';
import type { KnowledgeActivity } from '@/api/types/knowledge.types';
import styles from '../../knowledge.module.css';

/** Display the authenticated user's recent knowledge activity. */
export default function KnowledgeEventHistory({ events, loading, error, onRetry, page, pageSize, onPageChange, hasNextPage }: {
	events: KnowledgeActivity[];
	loading: boolean;
	error: Error | null;
	onRetry: () => void;
	page: number;
	pageSize: number;
	onPageChange: (page: number, pageSize: number) => void;
	hasNextPage: boolean;
}) {
	
	return <section className={styles.eventSection} aria-labelledby="knowledge-events-title">
		<div className={styles.progressHeader}><div><h3 id="knowledge-events-title">История знаний</h3><p>Хронология изменений и решений</p></div></div>
		{loading && <Spin />}
		{error && <Alert type="error" title="Не удалось загрузить историю" description={error.message} action={<Button onClick={onRetry}>Повторить</Button>} />}
		{!loading && !error && events.length === 0 && <p>Событий пока нет.</p>}
		{events.length > 0 && <>
			<ol className={styles.timeline}>
				{events.map((event) => <li key={event.id} className={styles.timelineItem}>
					<span className={styles.progressDot} data-complete={['knowledge_created', 'question_resolved', 'task_need_satisfied'].includes(event.kind)} aria-hidden="true" />
					<div className={styles.progressEvent}><div><strong>{event.actor_name}</strong> {describeKnowledgeEvent(event)}</div>
						{event.knowledge_id !== null && <Link className={styles.eventEntity} href={activityHref(event)}> «{activityEntity(event)}»</Link>}
						{event.knowledge_id === null && <span className={styles.eventEntity}> «{event.knowledge_title}»</span>}
						<time className={styles.eventTime} dateTime={event.created_at}>{new Date(event.created_at).toLocaleString('ru-RU')}</time></div>
				</li>)}
			</ol>
			<Pagination size="small" current={page} pageSize={pageSize} total={(page - 1) * pageSize + events.length + (hasNextPage ? 1 : 0)} showSizeChanger pageSizeOptions={[10, 20, 50]} onChange={onPageChange} />
		</>}
	</section>;
}

function describeKnowledgeEvent(event: KnowledgeActivity): string {
	switch (event.kind) {
		case 'knowledge_created': return 'добавил материал';
		case 'knowledge_updated': return 'обновил материал';
		case 'knowledge_deleted': return 'удалил материал';
		case 'question_created': return 'задал вопрос к материалу';
		case 'answer_created': return 'добавил ответ';
		case 'question_resolved': return 'решил вопрос к материалу';
		case 'knowledge_archived': return 'архивировал материал';
		case 'knowledge_restored': return 'восстановил материал';
		case 'task_need_opened': return 'переоткрыл потребность по задаче';
		case 'task_need_satisfied': return 'закрыл потребность по задаче';
		case 'task_need_added': return 'добавил знание в потребности задачи';
		case 'task_need_removed': return 'убрал знание из потребностей задачи';
		default: return '';
	}
}

function activityHref(event: KnowledgeActivity): string {
	if (event.task_id !== null && event.kind.startsWith('task_need_')) { return `/task/${event.task_id}` }
	const knowledgeUrl = `/projects/${event.project_id}/knowledge/${event.knowledge_id}`;
	return event.question_id === null ? knowledgeUrl : `${knowledgeUrl}#question-${event.question_id}`;
}

function activityEntity(event: KnowledgeActivity): string {
	if (event.kind.startsWith('task_need_')) { return event.entity_title ?? event.knowledge_title }
	if (event.kind === 'question_created' || event.kind === 'question_resolved') { return event.entity_title ?? event.knowledge_title }
	if (event.kind === 'answer_created') { return event.entity_title ?? event.knowledge_title }
	return event.knowledge_title;
}
