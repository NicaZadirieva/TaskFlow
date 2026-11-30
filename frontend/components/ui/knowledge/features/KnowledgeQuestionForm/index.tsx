'use client';
import { Form, Input, Button, Alert } from 'antd';
import createQuestion from '@/api/requests/knowledge/create_question/client/req';
import useKnowledgeAction from '@/hooks/useKnowledgeAction';

/** Add a question, linking the current task when opened from a task. */
export default function KnowledgeQuestionForm({ projectId, knowledgeId, taskId }: { projectId: number; knowledgeId: number; taskId?: number }) {
	const [form] = Form.useForm();
	const save = useKnowledgeAction(projectId, (input: { text: string }) => createQuestion(projectId, knowledgeId, { ...input, task_id: taskId }));
	return <Form form={form} layout="vertical" onFinish={async (values) => {
		try { await save.mutateAsync(values); form.resetFields() } catch { return }
	}}>
		<Form.Item name="text" label="Вопрос исполнителя" rules={[{ required: true, whitespace: true }]}><Input.TextArea maxLength={5000} /></Form.Item>
		{save.isError && <Alert type="error" title={save.error.message} />}
		<Button htmlType="submit" loading={save.isPending}>Задать вопрос</Button>
	</Form>;
}
