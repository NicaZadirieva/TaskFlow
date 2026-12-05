'use client';
import { Alert, Button } from 'antd';
import { useQueryClient } from '@tanstack/react-query';
import Link from 'next/link';
import type { KnowledgeEvent } from '@/api/types/knowledge.types';
import useKnowledgeEventRead from '@/hooks/useKnowledgeEventRead';

const titles: Record<KnowledgeEvent['kind'], string> = {
	knowledge_created: 'Новое знание в проекте',
	knowledge_updated: 'Знание обновлено',
	question_created: 'Новый вопрос исполнителя',
	question_resolved: 'Вопрос исполнителя решён',
	knowledge_archived: 'Материал архивирован',
	knowledge_restored: 'Материал восстановлен'
};

/** Show a durable knowledge event with actor, executor and an explicit read action. */
export default function KnowledgeEventNotification({ item, onOpen }: { item: KnowledgeEvent; onOpen: () => void }) {
	const read = useKnowledgeEventRead();
	const client = useQueryClient();
	return <Alert type="info" showIcon title={titles[item.kind]} description={<div>
		<Link href={`/projects/${item.project_id}/knowledge#knowledge-${item.knowledge_id}`} onClick={() => { void client.invalidateQueries({ queryKey: ['knowledge', item.project_id] }); onOpen() }}>{item.knowledge_title}</Link>
		<p>Автор действия: {item.actor_name}</p>
		{item.executor_name && <p>Исполнитель: {item.executor_name}</p>}
		<p>{new Date(item.created_at).toLocaleString('ru-RU')}</p>
		{read.isError && <p role="alert">{read.error.message}</p>}
		<Button loading={read.isPending} onClick={() => read.mutate(item.id)}>Прочитано</Button>
	</div>} />;
}
