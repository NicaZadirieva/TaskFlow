'use client';
import { useState } from 'react';
import { Alert, Button, Tag } from 'antd';
import { EyeOutlined, EyeInvisibleOutlined } from '@ant-design/icons';
import Link from 'next/link';
import type { Knowledge, KnowledgeContext } from '@/api/types/knowledge.types';
import { TenantRole } from '@/api/types/user.types';
import { awaitsKnowledgeResolution } from '@/utils/knowledgePreview';
import useKnowledgeView from '@/hooks/useKnowledgeView';
import KnowledgeTaskLinks from '../../features/KnowledgeTaskLinks';
import KnowledgeEditForm from '../../features/KnowledgeEditForm';
import KnowledgeInfo from '../../features/KnowledgeInfo';
import KnowledgeQuestion from '../../features/KnowledgeQuestion';
import KnowledgeQuestionForm from '../../features/KnowledgeQuestionForm';
import styles from '../../knowledge.module.css';

/** Show a compact knowledge summary with per-user views and an expandable full form. */
export default function KnowledgeEntry({ entry, context }: { entry: Knowledge; context: KnowledgeContext }) {
	const [expanded, setExpanded] = useState(false);
	const [preview, setPreview] = useState(false);
	const viewed = useKnowledgeView(context.projectId);
	const markViewed = () => { if (!entry.viewed && !viewed.isPending) { viewed.mutate(entry.id) } };
	return <article id={`knowledge-${entry.id}`} className={styles.entry}>
		<div className={styles.summary}>
			<a href={`#knowledge-${entry.id}`} className={styles.summaryLink} onClick={(event) => { event.preventDefault(); setPreview(true); markViewed() }}>
				<h3>{entry.title}</h3><p className={styles.description}>{entry.description}</p>
			</a>
			<span className={styles.viewed} role="img" aria-label={entry.viewed ? 'Просмотрено' : 'Не просмотрено'} title={entry.viewed ? 'Просмотрено' : 'Не просмотрено'}>{entry.viewed ? <EyeOutlined /> : <EyeInvisibleOutlined />}</span>
		</div>
		<div className={styles.entryMeta}>
			{awaitsKnowledgeResolution(entry) && <Tag color="orange">Ожидает решения</Tag>}
			<span className={styles.author}>Добавил: {entry.creator.name}{entry.creator.role === TenantRole.OWNER && ' · OWNER'}</span>
			<Link className={styles.knowledgeLink} href={`/tasks?ids=${entry.task_ids.join(',') || '0'}`}>Задачи с этим знанием ({entry.task_ids.length})</Link>
			<Button type="link" aria-expanded={expanded} aria-controls={`knowledge-form-${entry.id}`} onClick={() => { setExpanded(!expanded); if (!expanded) { markViewed() } }}>{expanded ? 'Свернуть' : 'Раскрыть'}</Button>
		</div>
		{viewed.isError && <Alert type="error" title={viewed.error.message} />}
		{expanded && <div id={`knowledge-form-${entry.id}`} className={styles.fullForm}>
			<KnowledgeEditForm key={`${entry.title}:${entry.description}`} entry={entry} canEdit={context.role === TenantRole.OWNER || (context.role === TenantRole.TEAM && entry.created_by === context.userId)} />
			{context.role !== TenantRole.CLIENT && <KnowledgeTaskLinks projectId={context.projectId} knowledgeId={entry.id} userId={context.userId} />}
			<h3>Вопросы и ответы</h3>
			{entry.questions.map((question) => <KnowledgeQuestion key={question.id} question={question} context={context} />)}
			{context.role !== TenantRole.CLIENT && <KnowledgeQuestionForm projectId={context.projectId} knowledgeId={entry.id} taskId={context.taskId} />}
		</div>}
		<KnowledgeInfo knowledge={preview ? entry : null} onClose={() => setPreview(false)} />
	</article>;
}
