'use client';
import KnowledgeFormShell from '../KnowledgeFormShell';
import styles from '../../knowledge.module.css';
import { Form, Input, Button, Alert, Divider } from 'antd';
import createKnowledge from '@/api/requests/knowledge/create_knowledge/client/req';
import useKnowledgeAction from '@/hooks/useKnowledgeAction';

/** Record a project knowledge need and retain the draft on errors. */
export default function KnowledgeEntryForm({
	projectId
}: {
	projectId: number;
}) {
	const [form] = Form.useForm();
	const save = useKnowledgeAction(
		projectId,
		(input: { title: string; description: string }) =>
			createKnowledge(projectId, input)
	);
	return (
		<KnowledgeFormShell title="Новое знание">
			<Form
				size="large"
				form={form}
				layout="vertical"
				onFinish={async (values) => {
					try {
						await save.mutateAsync(values);
						form.resetFields();
					} catch {
						return;
					}
				}}
			>
				<Form.Item
					name="title"
					label="Каких знаний не хватает"
					rules={[{ required: true, whitespace: true }]}
				>
					<Input maxLength={200} />
				</Form.Item>
				<Form.Item
					name="description"
					label="Описание знания"
					rules={[{ required: true, whitespace: true }]}
				>
					<Input.TextArea rows={4} maxLength={10000} />
				</Form.Item>
				{save.isError && <Alert type="error" title={save.error.message} />}
				<Divider className={styles.formDivider} />
				<div className={styles.formActions}>
					<Button
						size="large"
						type="primary"
						htmlType="submit"
						loading={save.isPending}
					>
						Добавить знание
					</Button>
				</div>
			</Form>
		</KnowledgeFormShell>
	);
}
