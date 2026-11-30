import { Alert } from 'antd';
import Link from 'next/link';
import type { KnowledgeNotification as Notification } from '@/api/types/knowledge.types';

/** Tell the owner which executor needs knowledge to complete a task. */
export default function KnowledgeNotification({ item, onOpen }: { item: Notification; onOpen: () => void }) {
	return <Alert type="warning" showIcon title="Нужно зарезолвить знания по задаче" description={<div>
		<Link href={`/task/${item.task_id}`} onClick={onOpen}>{item.task_title}</Link>
		<p>Исполнитель: {item.executor_name}</p>
		<ul>{item.knowledge.map((entry) => <li key={entry.id}>{entry.title}</li>)}</ul>
		<Link href={`/projects/${item.project_id}/knowledge?task=${item.task_id}`} onClick={onOpen}>Ответить на вопросы и зарезолвить знания</Link>
	</div>} />;
}
