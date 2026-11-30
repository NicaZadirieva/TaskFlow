'use client';
import KnowledgeFormShell from '../KnowledgeFormShell';
import styles from '../../knowledge.module.css';
import { Form, Input, Button, Alert, Checkbox, Divider } from 'antd';
import { useState } from 'react';
import createAnswer from '@/api/requests/knowledge/create_answer/client/req';
import type { AnswerInput } from '@/api/types/knowledge.types';
import useKnowledgeAction from '@/hooks/useKnowledgeAction';

/** Record internal answers or the full name and optional job title of an external client. */
export default function KnowledgeAnswerForm({ projectId, questionId, isClient }: { projectId: number; questionId: number; isClient: boolean }) {
	const [form] = Form.useForm();
	const [external, setExternal] = useState(false);
	const save = useKnowledgeAction(projectId, (input: AnswerInput) => createAnswer(projectId, questionId, input));
	return <KnowledgeFormShell title="Ответ на вопрос"><Form size="large" form={form} layout="vertical" onFinish={async (values) => {
		const input: AnswerInput = { text: values.text, is_client: external };
		if (external) { input.client_name = values.client_name; input.client_job_title = values.client_job_title?.trim() || undefined }
		try { await save.mutateAsync(input); form.resetFields(); setExternal(false) } catch { return }
	}}>
		<Form.Item name="text" label="Ответ" rules={[{ required: true, whitespace: true }]}><Input.TextArea rows={3} maxLength={10000} /></Form.Item>
		{isClient && <p>Ответ будет отмечен как client с вашим именем.</p>}
		{!isClient && <Checkbox checked={external} onChange={(event) => setExternal(event.target.checked)}>Ответ получен от клиента (client)</Checkbox>}
		{external && <>
			<Form.Item name="client_name" label="ФИО клиента" rules={[{ required: true, whitespace: true }]}><Input maxLength={200} /></Form.Item>
			<Form.Item name="client_job_title" label="Должность клиента (необязательно)"><Input maxLength={150} /></Form.Item>
		</>}
		{save.isError && <Alert type="error" title={save.error.message} />}
		<Divider className={styles.formDivider} /><div className={styles.formActions}><Button size="large" type="primary" htmlType="submit" loading={save.isPending}>Добавить ответ</Button></div>
	</Form></KnowledgeFormShell>;
}
