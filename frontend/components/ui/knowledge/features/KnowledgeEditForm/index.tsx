'use client';
import { Form, Input, Button, Alert, Divider } from 'antd';
import type { Knowledge } from '@/api/types/knowledge.types';
import updateKnowledge from '@/api/requests/knowledge/update_knowledge/client/req';
import useKnowledgeAction from '@/hooks/useKnowledgeAction';
import KnowledgeFormShell from '../KnowledgeFormShell';
import styles from '../../knowledge.module.css';

/** Edit knowledge content while preserving the draft when saving fails. */
export default function KnowledgeEditForm({ entry, canEdit = true }: { entry: Knowledge; canEdit?: boolean }) {
	const save = useKnowledgeAction(entry.project_id, (input: { title: string; description: string }) => updateKnowledge(entry.project_id, entry.id, input));
	return <KnowledgeFormShell title="Содержание знания"><Form size="large" disabled={!canEdit} layout="vertical" initialValues={entry} onFinish={(values) => save.mutate({ title: values.title, description: values.description })}>
		<Form.Item name="title" label="Название знания" rules={[{ required: true, whitespace: true }]}><Input maxLength={200} /></Form.Item>
		<Form.Item name="description" label="Общее саммари знания" rules={[{ required: true, whitespace: true }]}><Input.TextArea rows={4} maxLength={10000} /></Form.Item>
		{save.isError && <Alert type="error" title={save.error.message} />}
		{save.isSuccess && <Alert type="success" title="Знание сохранено" />}
		{canEdit && <><Divider className={styles.formDivider} /><div className={styles.formActions}><Button size="large" type="primary" htmlType="submit" loading={save.isPending}>Сохранить знание</Button></div></>}
	</Form></KnowledgeFormShell>;
}
