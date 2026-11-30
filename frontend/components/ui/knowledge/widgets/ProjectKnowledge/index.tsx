'use client';
import { useQuery } from '@tanstack/react-query';
import { Alert, Button, Spin } from 'antd';
import getKnowledge from '@/api/requests/knowledge/get_knowledge/client/req';
import type { KnowledgeContext } from '@/api/types/knowledge.types';
import { TenantRole } from '@/api/types/user.types';
import KnowledgeEntry from '../../entities/KnowledgeEntry';
import KnowledgeCreate from '../../entities/KnowledgeCreate';
import styles from '../../knowledge.module.css';

/** Show the project knowledge base, also usable while executing a task. */
export default function ProjectKnowledge(context: KnowledgeContext) {
	const query = useQuery({ queryKey: ['knowledge', context.projectId, context.userId, context.role], queryFn: () => getKnowledge(context.projectId) });
	return <section className={styles.base} aria-label="База знаний проекта">
		<h2>База знаний проекта</h2>
		{context.taskId && <p>Новые вопросы будут связаны с задачей #{context.taskId}.</p>}
		{query.isPending && <Spin />}
		{query.isError && <Alert type="error" title="Не удалось загрузить базу знаний" action={<Button onClick={() => void query.refetch()}>Повторить</Button>} />}
		{query.data?.length === 0 && <p>Знаний пока нет. Укажите, какой информации не хватает для работы.</p>}
		{query.data?.map((entry) => <KnowledgeEntry key={entry.id} entry={entry} context={context} />)}
		{query.isSuccess && context.role !== TenantRole.CLIENT && <KnowledgeCreate projectId={context.projectId} />}
	</section>;
}
