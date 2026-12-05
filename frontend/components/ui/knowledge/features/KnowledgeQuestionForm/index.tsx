'use client';
import styles from '../../knowledge.module.css';
import { Form, Input, Button, Alert, Select } from 'antd';
import { useState } from 'react';
import createQuestion from '@/api/requests/knowledge/create_question/client/req';
import useKnowledgeAction from '@/hooks/useKnowledgeAction';

/** Ask about a chosen knowledge entry or the entry currently being viewed. */
export default function KnowledgeQuestionForm({ projectId, knowledgeId, knowledgeOptions, taskId }: { projectId: number; knowledgeId?: number; knowledgeOptions?: { id: number; title: string }[]; taskId?: number }) {
	const [form] = Form.useForm();
	const [questionText, setQuestionText] = useState('');
	const save = useKnowledgeAction(projectId, (input: { text: string; selectedKnowledgeId?: number }) => {
		const selectedKnowledgeId = knowledgeId ?? input.selectedKnowledgeId;
		if (selectedKnowledgeId === undefined) { throw new Error('Выберите материал для вопроса') }
		return createQuestion(projectId, selectedKnowledgeId, { text: input.text, task_id: taskId });
	});
	return <section className={styles.questionComposer} aria-label="Новый вопрос">
		<h3>Новый вопрос</h3>
		<Form form={form} onValuesChange={(_, values) => setQuestionText(values.text ?? '')} onFinish={async (values) => {
			try { await save.mutateAsync({ text: values.text, selectedKnowledgeId: values.selectedKnowledgeId }); form.resetFields(); setQuestionText('') } catch { return }
		}}>
			{knowledgeId === undefined && <Form.Item name="selectedKnowledgeId" rules={[{ required: true, message: 'Выберите материал' }]}><Select aria-label="Материал для вопроса" placeholder="Выберите материал" options={(knowledgeOptions ?? []).map((item) => ({ value: item.id, label: item.title }))} /></Form.Item>}
			<Form.Item name="text" rules={[{ required: true, whitespace: true, message: 'Введите вопрос' }]}>
				<Input.TextArea aria-label="Текст нового вопроса" placeholder="Опишите вопрос…" autoSize={{ minRows: 2, maxRows: 6 }} maxLength={5000} />
			</Form.Item>
			<div className={styles.questionComposerFooter}>
				{save.isError && <Alert type="error" title={save.error.message} />}
				<Button type="primary" htmlType="submit" loading={save.isPending} disabled={!questionText.trim() || (knowledgeId === undefined && !(knowledgeOptions?.length))}>Отправить вопрос</Button>
			</div>
		</Form>
	</section>;
}
