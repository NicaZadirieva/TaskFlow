'use client';
import type { Knowledge, KnowledgeContext } from '@/api/types/knowledge.types';
import { TenantRole } from '@/api/types/user.types';
import KnowledgeQuestion from '../../features/KnowledgeQuestion';
import KnowledgeQuestionForm from '../../features/KnowledgeQuestionForm';
import styles from '../../knowledge.module.css';

/** Show an entry and its executor questions in the project knowledge base. */
export default function KnowledgeEntry({ entry, context }: { entry: Knowledge; context: KnowledgeContext }) {
	return <article className={styles.entry}>
		<h3>{entry.title}</h3><p className={styles.text}>{entry.description}</p>
		{entry.questions.map((question) => <KnowledgeQuestion key={question.id} question={question} context={context} />)}
		{context.role !== TenantRole.CLIENT && <KnowledgeQuestionForm projectId={context.projectId} knowledgeId={entry.id} taskId={context.taskId} />}
	</article>;
}
