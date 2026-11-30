'use client';
import { Modal, Tag } from 'antd';
import Link from 'next/link';
import type { Knowledge } from '@/api/types/knowledge.types';
import { knowledgePreview } from '@/utils/knowledgePreview';
import styles from '../../knowledge.module.css';

/** Preview the latest question/answer or accepted resolution within modal bounds. */
export default function KnowledgeInfo({ knowledge, onClose }: { knowledge: Knowledge | null; onClose: () => void }) {
	const preview = knowledge ? knowledgePreview(knowledge) : undefined;
	return <Modal title={knowledge?.title} open={knowledge !== null} onCancel={onClose} footer={null} destroyOnHidden classNames={{ body: styles.modalBody, header: styles.modalHeader }}>
		<p className={styles.text}>{knowledge?.description}</p>
		{knowledge && <p className={styles.author}>Добавил: {knowledge.creator.name}{knowledge.creator.role === 'OWNER' && ' · OWNER'}</p>}
		{knowledge && <Link className={styles.knowledgeLink} href={`/tasks?ids=${knowledge.task_ids.join(',') || '0'}`}>Задачи с этим знанием ({knowledge.task_ids.length})</Link>}
		{!preview && <p>Вопросов и ответов пока нет.</p>}
		{preview && <section className={styles.question}>
			<h4>{preview.question.text}</h4><Tag>{preview.question.resolved ? 'Решён' : 'Открыт'}</Tag>
			{preview.answer && <blockquote className={styles.answer}>
				<p>{preview.answer.text}</p>
				{preview.answer.is_client && <p><Tag>client</Tag>{preview.answer.client_name}{preview.answer.client_job_title && ` — ${preview.answer.client_job_title}`}</p>}
				{preview.question.accepted_answer_id === preview.answer.id && <Tag color="green">Принятый ответ</Tag>}
			</blockquote>}
			{preview.answer && !preview.question.resolved && <Tag color="orange">Ожидает решения</Tag>}
			{!preview.answer && <p>Ответа пока нет.</p>}
			{preview.question.resolution_reason && <p>Решение: {preview.question.resolution_reason}</p>}
		</section>}
	</Modal>;
}
