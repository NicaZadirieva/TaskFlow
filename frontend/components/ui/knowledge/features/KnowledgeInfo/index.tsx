'use client';
import { Modal, Tag } from 'antd';
import type { Knowledge } from '@/api/types/knowledge.types';
import styles from '../../knowledge.module.css';

/** Preview knowledge and its answers without leaving the task card. */
export default function KnowledgeInfo({ knowledge, onClose }: { knowledge: Knowledge | null; onClose: () => void }) {
	return <Modal title={knowledge?.title} open={knowledge !== null} onCancel={onClose} footer={null}>
		<p className={styles.text}>{knowledge?.description}</p>
		{knowledge?.questions.map((question) => <section key={question.id} className={styles.question}>
			<h4>{question.text}</h4><Tag>{question.resolved ? 'Решён' : 'Открыт'}</Tag>
			{question.answers.map((answer) => <blockquote key={answer.id} className={styles.answer}>
				<p>{answer.text}</p>
				{answer.is_client && <p><Tag>client</Tag>{answer.client_name}{answer.client_job_title && ` — ${answer.client_job_title}`}</p>}
				{question.accepted_answer_id === answer.id && <Tag color="green">Принятый ответ</Tag>}
			</blockquote>)}
			{question.resolution_reason && <p>Решение: {question.resolution_reason}</p>}
		</section>)}
	</Modal>;
}
