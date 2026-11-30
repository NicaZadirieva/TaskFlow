'use client';
import KnowledgeFormShell from '../KnowledgeFormShell';
import styles from '../../knowledge.module.css';
import { Form, Input, Button, Alert, Divider } from 'antd';
import createQuestion from '@/api/requests/knowledge/create_question/client/req';
import useKnowledgeAction from '@/hooks/useKnowledgeAction';

/** Add a question, linking the current task when opened from a task. */
export default function KnowledgeQuestionForm({ projectId, knowledgeId, taskId }: { projectId: number; knowledgeId: number; taskId?: number }) {
	const [form] = Form.useForm();
	const save = useKnowledgeAction(projectId, (input: { text: string }) => createQuestion(projectId, knowledgeId, { ...input, task_id: taskId }));
	return <KnowledgeFormShell title="Новый вопрос"><Form size="large" form={form} layout="vertical" onFinish={async (values) => {
		try { await save.mutateAsync(values); form.resetFields() } catch { return }
	}}>
		<Form.Item name="text" label="Вопрос исполнителя" rules={[{ required: true, whitespace: true }]}><Input.TextArea rows={3} maxLength={5000} /></Form.Item>
		{save.isError && <Alert type="error" title={save.error.message} />}
		<Divider className={styles.formDivider} /><div className={styles.formActions}><Button size="large" type="primary" htmlType="submit" loading={save.isPending}>Задать вопрос</Button></div>
	</Form></KnowledgeFormShell>;
}
