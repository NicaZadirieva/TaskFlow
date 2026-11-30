'use client';
import KnowledgeFormShell from '../KnowledgeFormShell';
import styles from '../../knowledge.module.css';
import { Form, Input, Button, Alert, Select, Divider } from 'antd';
import resolveQuestion from '@/api/requests/knowledge/resolve_question/client/req';
import type { KnowledgeQuestion } from '@/api/types/knowledge.types';
import useKnowledgeAction from '@/hooks/useKnowledgeAction';

/** Resolve a question with a reason, an accepted answer, or both. */
export default function KnowledgeResolutionForm({ projectId, question }: { projectId: number; question: KnowledgeQuestion }) {
	const save = useKnowledgeAction(projectId, (input: { reason?: string; accepted_answer_id?: number }) => resolveQuestion(projectId, question.id, input));
	return <KnowledgeFormShell title="Решение вопроса"><Form size="large" layout="vertical" onFinish={(values) => {
		const reason = values.reason?.trim() || undefined;
		save.mutate({ reason, accepted_answer_id: values.accepted_answer_id });
	}}>
		<Form.Item name="accepted_answer_id" label="Принятый ответ"><Select allowClear options={question.answers.map((answer) => ({ value: answer.id, label: answer.text }))} /></Form.Item>
		<Form.Item name="reason" label="Причина закрытия (обязательна без принятого ответа)" dependencies={['accepted_answer_id']} rules={[({ getFieldValue }) => ({ validator: (_, value: string | undefined) => {
			if (value?.trim() || getFieldValue('accepted_answer_id') != null) { return Promise.resolve() }
			return Promise.reject(new Error('Укажите причину или выберите принятый ответ'));
		} })]}><Input.TextArea rows={3} maxLength={5000} /></Form.Item>
		{save.isError && <Alert type="error" title={save.error.message} />}
		<Divider className={styles.formDivider} /><div className={styles.formActions}><Button size="large" type="primary" htmlType="submit" loading={save.isPending}>Зарезолвить вопрос</Button></div>
	</Form></KnowledgeFormShell>;
}
