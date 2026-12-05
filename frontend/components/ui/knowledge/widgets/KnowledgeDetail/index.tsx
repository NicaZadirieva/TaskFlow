'use client';
import Link from 'next/link';
import { Alert, Button, Spin } from 'antd';
import { useQuery } from '@tanstack/react-query';
import getKnowledge from '@/api/requests/knowledge/get_knowledge/client/req';
import type { KnowledgeContext } from '@/api/types/knowledge.types';
import KnowledgeEntry from '../../entities/KnowledgeEntry';
import styles from '../../knowledge.module.css';

/** Show one project knowledge item with its questions and actions expanded. */
export default function KnowledgeDetail({ context, knowledgeId }: { context: KnowledgeContext; knowledgeId: number }) {
	const query = useQuery({ queryKey: ['knowledge', context.projectId, context.userId, context.role], queryFn: () => getKnowledge(context.projectId) });
	const entry = query.data?.find((item) => item.id === knowledgeId);
	return <main className={styles.detailPage}>
		<Link href={`/projects/${context.projectId}/knowledge`}>К знаниям проекта</Link>
		{query.isPending && <Spin />}
		{query.isError && <Alert type="error" title="Не удалось загрузить знание" action={<Button onClick={() => void query.refetch()}>Повторить</Button>} />}
		{query.isSuccess && !entry && <Alert type="warning" title="Материал не найден в этом проекте" />}
		{entry && <KnowledgeEntry entry={entry} context={context} openQuestionCount={entry.questions.filter((question) => !question.resolved).length} initialExpanded />}
	</main>;
}
