'use client';
import { Tag } from 'antd';
import Link from 'next/link';
import type { KnowledgeContext, KnowledgeQuestion as Question } from '@/api/types/knowledge.types';
import { TenantRole } from '@/api/types/user.types';
import KnowledgeAnswerForm from '../KnowledgeAnswerForm';
import KnowledgeResolutionForm from '../KnowledgeResolutionForm';
import styles from '../../knowledge.module.css';

/** Display question history and actions available to the current participant. */
export default function KnowledgeQuestion({ question, context }: { question: Question; context: KnowledgeContext }) {
	const canResolve = context.role === TenantRole.OWNER || (context.role === TenantRole.TEAM && context.userId === question.created_by);
	return <section className={styles.question}>
		<h4>{question.text}</h4>
		<Tag color={question.resolved ? 'green' : 'orange'}>{question.resolved ? 'Решён' : 'Открыт'}</Tag>
		{question.task_id && context.role !== TenantRole.CLIENT && <Link href={`/task/${question.task_id}`}>Задача #{question.task_id}</Link>}
		{question.answers.map((answer) => <blockquote key={answer.id} className={styles.answer}>
			<p>{answer.text}</p>
			{answer.is_client && <p><Tag>client</Tag>{answer.client_name}{answer.client_job_title && ` — ${answer.client_job_title}`}</p>}
			{question.accepted_answer_id === answer.id && <Tag color="green">Принятый ответ</Tag>}
		</blockquote>)}
		{!question.resolved && question.answers.length > 0 && <p><Tag color="orange">Ожидает решения</Tag>Ответ требует явного решения, в том числе для вопросов OWNER.</p>}
		{question.resolved && <p>Решение: {question.resolution_reason || 'Принят ответ'} · Пользователь #{question.resolved_by}</p>}
		{!question.resolved && <>
			<KnowledgeAnswerForm projectId={context.projectId} questionId={question.id} isClient={context.role === TenantRole.CLIENT} />
			{canResolve && <KnowledgeResolutionForm projectId={context.projectId} question={question} />}
		</>}
	</section>;
}
